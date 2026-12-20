"""
Radar APS — comparação entre estados e ranking de municípios de todos os estados coletados.

Só lê as tabelas radar_aps_* (dado público agregado). Chama-se "nacional" apenas quando as 27 UFs têm resultado no
quadrimestre; antes disso a resposta diz quais estados entraram (`completo`=False). O índice do estado é o mesmo
índice do município, calculado sobre a soma das avaliações de todas as equipes do estado.
"""
from __future__ import annotations

import unicodedata
from statistics import median

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.radar_aps import RadarApsColeta, RadarApsMunicipio, RadarApsResultado
from services import radar_aps as radar
from services import radar_aps_coleta as coleta
from services.siaps_publico import rotulo_quadrimestre

POR_PAGINA = 50
CAMPOS = tuple(radar.calcular([]))
_memoria: dict[tuple, dict] = {}      # cálculo por quadrimestre e recorte, só da coleta mais recente


def _sem_acento(t: str) -> str:
    return unicodedata.normalize("NFD", t).encode("ascii", "ignore").decode().lower()


async def _quadrimestres(db: AsyncSession, ufs: list[str]) -> list[str]:
    return sorted((await db.execute(select(RadarApsResultado.quadrimestre).where(
        RadarApsResultado.uf.in_(ufs), RadarApsResultado.ativa.is_(True)).distinct())).scalars(), reverse=True)


async def _calculado(db: AsyncSession, ufs: list[str], quad: str, recorte: str) -> dict:
    """{municipios: {ibge6: (uf, valores na ordem de CAMPOS)}, estados: {uf: contagens e índice}}. Tupla porque são 5.571 por cálculo."""
    versao = (await db.execute(select(func.max(RadarApsColeta.id)).where(RadarApsColeta.sucesso.is_(True)))).scalar()
    chave = (id(db.get_bind()), versao, tuple(ufs), quad, recorte)
    if chave in _memoria:
        return _memoria[chave]
    for velha in [k for k in _memoria if k[:3] != chave[:3]]:
        del _memoria[velha]
    muns, soma = {}, {}
    for uf, ibge6, comp in await db.execute(select(
            RadarApsResultado.uf, RadarApsResultado.ibge6, RadarApsResultado.componentes).where(
            RadarApsResultado.uf.in_(ufs), RadarApsResultado.quadrimestre == quad, RadarApsResultado.ativa.is_(True))):
        muns[ibge6] = (uf, tuple(radar.calcular(comp, recorte).values()))
        soma.setdefault(uf, []).extend(comp)
    r = {"municipios": muns, "estados": {uf: radar.calcular(c, recorte) for uf, c in soma.items()}}
    if len(_memoria) >= 10:                      # cada cálculo do país ocupa alguns MB e leva menos de 0,1 s
        _memoria.pop(next(iter(_memoria)))
    _memoria[chave] = r
    return r


def _indice(valores: tuple) -> float | None:
    return valores[CAMPOS.index("indice")]


async def _base(db: AsyncSession, quadrimestre: str | None, recorte: str) -> tuple[dict, list[str], dict, dict]:
    ufs = coleta.ufs_habilitadas()
    quads = await _quadrimestres(db, ufs)
    q = quadrimestre if quadrimestre in quads else (quads[0] if quads else None)
    i = quads.index(q) if q else 0
    anterior = quads[i + 1] if q and i + 1 < len(quads) else None
    vazio: dict = {"municipios": {}, "estados": {}}
    atual = await _calculado(db, ufs, q, recorte) if q else vazio
    ant = await _calculado(db, ufs, anterior, recorte) if anterior else vazio
    com = [u for u in ufs if u in atual["estados"]]
    return ({"quadrimestre": q, "quadrimestre_anterior": anterior, "recorte": recorte,
             "quadrimestres": [{"id": x, "nome": rotulo_quadrimestre(x)} for x in quads],
             "completo": len(com) == len(coleta.COD_UF), "estados_com_dado": len(com),
             "situacao_dado": "oficial_publicado" if com else "nao_disponivel"}, ufs, atual, ant)


async def estados(db: AsyncSession, uf_sessao: str = "", quadrimestre: str | None = None, recorte: str = "geral") -> dict:
    base, ufs, atual, ant = await _base(db, quadrimestre, recorte)
    regiao = dict((await db.execute(select(RadarApsMunicipio.uf, func.max(RadarApsMunicipio.regiao)).group_by(
        RadarApsMunicipio.uf))).tuples().all())
    por_uf: dict[str, list[float]] = {}
    for uf, c in atual["municipios"].values():
        if _indice(c) is not None:
            por_uf.setdefault(uf, []).append(_indice(c))
    pos = radar.posicoes({u: c["indice"] for u, c in atual["estados"].items()})
    pos_ant = radar.posicoes({u: c["indice"] for u, c in ant["estados"].items()})
    linhas = [{"uf": u, "nome": coleta.NOME_UF[u], "regiao": regiao.get(u), **c, "posicao": pos.get(u),
               "municipios_avaliados": len(por_uf.get(u, [])),
               "mediana": round(median(por_uf[u]), 1) if por_uf.get(u) else None,
               "indice_anterior": ant["estados"].get(u, {}).get("indice"), "posicao_anterior": pos_ant.get(u),
               "do_usuario": u == uf_sessao} for u, c in atual["estados"].items()]
    linhas.sort(key=lambda x: (x["posicao"] is None, x["posicao"] or 0, x["nome"]))
    return {**base, "estados": linhas, "sem_dado": [coleta.NOME_UF[u] for u in ufs if u not in atual["estados"]]}


async def municipios(db: AsyncSession, ibge_sessao: str = "", quadrimestre: str | None = None, recorte: str = "geral",
                     porte: str | None = None, regiao_pais: str | None = None, busca: str | None = None,
                     pagina: int = 1) -> dict:
    """Ranking de todos os municípios coletados, em páginas. A busca por nome não muda a posição."""
    base, ufs, atual, ant = await _base(db, quadrimestre, recorte)
    muns = (await db.execute(select(
        RadarApsMunicipio.ibge6, RadarApsMunicipio.ibge7, RadarApsMunicipio.nome, RadarApsMunicipio.uf,
        RadarApsMunicipio.regiao, RadarApsMunicipio.populacao).where(RadarApsMunicipio.uf.in_(ufs)))).all()
    grupo = [m for m in muns if (not porte or radar.porte(m.populacao) == porte)
             and (not regiao_pais or m.regiao == regiao_pais)]
    nada = (None, tuple(radar.calcular([], recorte).values()))
    ind = {m.ibge6: dict(zip(CAMPOS, atual["municipios"].get(m.ibge6, nada)[1])) for m in grupo}
    ind_ant = {m.ibge6: _indice(ant["municipios"].get(m.ibge6, nada)[1]) for m in grupo}
    pos = radar.posicoes({k: v["indice"] for k, v in ind.items()})
    pos_ant = radar.posicoes(ind_ant)

    def linha(m) -> dict:
        return {"ibge": m.ibge7, "nome": m.nome, "uf": m.uf, "populacao": m.populacao, **ind[m.ibge6],
                "posicao": pos.get(m.ibge6), "posicao_anterior": pos_ant.get(m.ibge6),
                "indice_anterior": ind_ant[m.ibge6], "do_usuario": m.ibge7 == ibge_sessao}

    termo = _sem_acento((busca or "").strip())
    achados = [m for m in grupo if termo in _sem_acento(m.nome)] if termo else grupo
    achados.sort(key=lambda m: (m.ibge6 not in pos, pos.get(m.ibge6, 0), m.nome, m.uf))
    com = [v["indice"] for v in ind.values() if v["indice"] is not None]
    meu = next((m for m in grupo if m.ibge7 == ibge_sessao), None)
    return {**base, "municipios": [linha(m) for m in achados[(pagina - 1) * POR_PAGINA:pagina * POR_PAGINA]],
            "pagina": pagina, "paginas": max(1, -(-len(achados) // POR_PAGINA)), "encontrados": len(achados),
            "avaliados": len(pos), "total": len(grupo), "mediana": round(median(com), 1) if com else None,
            "regioes_pais": sorted({m.regiao for m in muns if m.regiao}), "meu_municipio": linha(meu) if meu else None}
