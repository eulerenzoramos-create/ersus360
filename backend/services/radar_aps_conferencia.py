"""
Radar APS — conferência dos dados (área restrita, sempre o município da sessão).

Confronta fontes oficiais entre si e com os cálculos do ERSUS360. Serve para validar um município antes de usar o Radar em
decisão ou documento. Três respostas possíveis: confere, diverge ou sem dado. Nada é corrigido nem gravado.
"""
from __future__ import annotations

from collections import Counter

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.radar_aps import RadarApsMunicipio
from models.siaps_publico import SiapsQuadrimestreEquipe
from services import radar_aps as radar
from services import radar_aps_financeiro as financeiro
from services import radar_aps_vinculo as vinculo
from services import siaps_faixas as faixas
from services.siaps_publico import rotulo_quadrimestre

NOME = {"CVAT": "Vínculo", "QUALIDADE": "Qualidade"}
CLASSE = {"otimo": "Ótimo", "bom": "Bom", "suficiente": "Suficiente", "regular": "Regular"}


def _item(id_: str, nome: str, total: int, divergencias: list[str], unidade: str, falta: str) -> dict:
    """Sem nada para comparar é "sem dado", nunca "confere"."""
    if not total:
        return {"id": id_, "nome": nome, "situacao": "sem_dado", "resultado": falta, "divergencias": []}
    return {"id": id_, "nome": nome, "situacao": "diverge" if divergencias else "confere",
            "resultado": f"{total - len(divergencias)} de {total} {unidade}", "divergencias": divergencias}


def publico_x_restrito(componentes: list[dict], equipes: list[SiapsQuadrimestreEquipe]) -> tuple[int, list[str]]:
    """Contagem publicada × soma das equipes capturadas. Só compara o que a área pública publica (o vínculo da eSFR, não)."""
    cont = Counter((e.componente, e.sg_equipe, e.classificacao) for e in equipes)
    total, dif = 0, []
    for i in componentes:
        total += 1
        fora = [f"{CLASSE[c]} {i[c]} na pública e {cont[i['origem'], i['equipe'], c]} na restrita" for c in radar.CLASSES
                if i[c] != cont[i["origem"], i["equipe"], c]]
        if fora:
            dif.append(f"{NOME.get(i['origem'], i['origem'])} {i['equipe']}: {'; '.join(fora)}")
    return total, dif


def indicadores_x_ficha(equipes: list[SiapsQuadrimestreEquipe]) -> tuple[int, list[str]]:
    total, dif = 0, []
    for e in equipes:
        if e.quadrimestre < faixas.VALE_DESDE:
            continue
        for i in e.indicadores or []:
            c, esperado = i.get("classificacao"), faixas.classificar(i["codigo"], i.get("score"))
            if c not in faixas.ORDEM or esperado is None:
                continue
            total += 1
            if c != esperado:
                dif.append(f"{e.equipe or e.ine}, {i['codigo']}: SIAPS {CLASSE[c]}, ficha técnica {CLASSE[esperado]}")
    return total, dif


async def painel(db: AsyncSession, municipio_id: int, ibge: str) -> dict:
    mun = (await db.execute(select(RadarApsMunicipio).where(RadarApsMunicipio.ibge7 == ibge))).scalar_one_or_none()
    res = await radar._resultados(db, mun.uf) if mun else {}
    equipes = list((await db.execute(select(SiapsQuadrimestreEquipe).where(
        SiapsQuadrimestreEquipe.municipio_id == municipio_id, SiapsQuadrimestreEquipe.ativa.is_(True)))).scalars())
    comuns = sorted({q for q, r in res.items() if mun.ibge6 in r} & {e.quadrimestre for e in equipes}) if mun else []
    itens = []

    q = comuns[-1] if comuns else None
    do_q = [e for e in equipes if e.quadrimestre == q and e.equipe_valida is not False]
    total, dif = publico_x_restrito(res[q][mun.ibge6].componentes, do_q) if q else (0, [])
    itens.append(_item("publico_restrito", f"Classificação das equipes: área pública × área restrita do SIAPS{f', {rotulo_quadrimestre(q)}' if q else ''}",
                       total, dif, "grupos de equipes iguais", "Falta a coleta pública ou a captura da área restrita do mesmo quadrimestre."))

    total, dif = indicadores_x_ficha([e for e in equipes if e.equipe_valida is not False])
    itens.append(_item("indicadores_ficha", "Classificação dos indicadores: SIAPS × faixas das fichas técnicas", total, dif, "resultados iguais",
                       f"Falta a captura da área restrita a partir do {rotulo_quadrimestre(faixas.VALE_DESDE)}."))

    v = await vinculo.painel(db, municipio_id, ibge)
    tem = v["situacao_dado"] == "oficial"
    nao = [f"{e['nome']}: publicada {vinculo._nt(e['nota_siaps'])}, recalculada {vinculo._nt(e['calculo']['nota'])}" for e in v["equipes"]
           if e.get("confere") is False] if tem else []
    itens.append(_item("vinculo", "Nota do vínculo: SIAPS × cálculo pela nota técnica", v["com_nota"] if tem else 0, nao, "notas iguais",
                       "Falta importar o relatório CVAT, Visão por Competência, do SIAPS."))

    f = await financeiro.painel(db, municipio_id)
    conf = [c for c in f.get("conferencia", []) if c["pela_norma"] is not None]
    nao = [f"{c['componente']}: pago {_brl(c['pago'])}, pela norma {_brl(c['pela_norma'])}" for c in conf if c["situacao"] == "divergente"]
    itens.append(_item("pagamento", f"Pagamento por componente: e-Gestor × portarias{', ' + f['parcela_rotulo'] if conf else ''}", len(conf), nao, "componentes iguais",
                       "Falta o Relatório de Pagamento do e-Gestor."))
    return {"itens": itens, **{s: sum(i["situacao"] == s for i in itens) for s in ("confere", "diverge", "sem_dado")}}


def _brl(v: float) -> str:
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
