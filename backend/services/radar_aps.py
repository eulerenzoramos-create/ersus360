"""
Radar APS — índice próprio do ERSUS360, ranking e histórico.

ÍNDICE ERSUS360 DE DESEMPENHO (metodologia própria, NÃO é nota do Ministério da Saúde)
  Cada equipe avaliada vale a fração do valor máximo mensal que a sua classificação alcança na tabela da
  portaria (ex.: vínculo da eSF — Ótimo 8.000, Bom 6.000, Suficiente 4.000, Regular 2.000 → 100/75/50/25%).
  O índice é a média dessas frações, de 0 a 100. Não é percentual de produção nem de população atendida, e
  não é o valor pago (há regra de transição no pagamento).

Uma única escala (a tabela mais recente) vale para todos os quadrimestres: assim, mudança de valor em portaria
não vira melhora ou piora artificial no histórico.
"""
from __future__ import annotations

from statistics import median

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.radar_aps import RadarApsMalha, RadarApsMunicipio, RadarApsRegiaoSaude, RadarApsResultado
from services import aps_parametros as ap
from services import radar_aps_coleta as coleta
from services.siaps_publico import rotulo_quadrimestre

VERSAO_METODOLOGIA = "1.0"
CLASSES = ap.CLASSES
# (origem no SIAPS, tipo de equipe) → tabela de valores usada como escala
TABELA = {("CVAT", "eSF"): "vinculo.eSF", ("CVAT", "eAP"): "vinculo.eAP30", ("CVAT", "eSFR"): "vinculo.eSFR",
          ("QUALIDADE", "eSF"): "qualidade.eSF", ("QUALIDADE", "eAP"): "qualidade.eAP30",
          ("QUALIDADE", "eSFR"): "qualidade.eSFR", ("QUALIDADE", "eCR"): "qualidade.eCR.III",
          ("QUALIDADE", "eSB"): "qualidade.eSB.I", ("QUALIDADE", "eMulti"): "qualidade.eMulti.ampliada"}
RECORTES = {
    "geral": ("Geral", tuple(TABELA)),
    "vinculo": ("Vínculo e acompanhamento", tuple(k for k in TABELA if k[0] == "CVAT")),
    "qualidade": ("Qualidade (eSF, eAP, eSFR e eCR)", tuple(("QUALIDADE", e) for e in ("eSF", "eAP", "eSFR", "eCR"))),
    "bucal": ("Saúde bucal (eSB)", (("QUALIDADE", "eSB"),)),
    "emulti": ("eMulti", (("QUALIDADE", "eMulti"),)),
}
PORTES = {"ate20": ("Até 20 mil", 0, 20_000), "ate50": ("Mais de 20 mil a 50 mil", 20_001, 50_000),
          "ate100": ("Mais de 50 mil a 100 mil", 50_001, 100_000), "acima100": ("Mais de 100 mil", 100_001, None)}


def _valores(prefixo: str) -> tuple[dict[str, float], str]:
    """Tabela mais recente da portaria para o prefixo, com a norma."""
    v = {c: ap.BASE.get(f"{prefixo}.{c}") for c in CLASSES}
    for chave, _vig, valor, norma, _fonte in sorted(ap.VERSOES, key=lambda x: x[1]):
        p, _, c = chave.rpartition(".")
        if p == prefixo and c in v:
            v[c] = (valor, norma)
    return {c: float(v[c][0]) for c in CLASSES}, v["otimo"][1]


def _escala() -> dict[tuple[str, str], dict[str, float]]:
    saida = {}
    for k, prefixo in TABELA.items():
        v, _ = _valores(prefixo)
        saida[k] = {c: v[c] / v["otimo"] for c in CLASSES}
    return saida


ESCALA = _escala()


def calcular(componentes: list[dict], recorte: str = "geral") -> dict:
    """Contagens somadas e índice do recorte. Sem equipe avaliada → índice None (nunca zero)."""
    chaves = RECORTES[recorte][1]
    cont, soma = dict.fromkeys(CLASSES, 0), 0.0
    for i in componentes:
        k = (i["origem"], i["equipe"])
        if k in chaves:
            for c in CLASSES:
                cont[c] += i[c]
                soma += i[c] * ESCALA[k][c]
    n = sum(cont.values())
    return {**cont, "avaliacoes": n, "indice": round(100 * soma / n, 1) if n else None}


def porte(populacao: int | None) -> str | None:
    if populacao is None:
        return None
    return next(k for k, (_r, a, b) in PORTES.items() if populacao >= a and (b is None or populacao <= b))


def posicoes(indices: dict[str, float | None]) -> dict[str, int]:
    """Posição com empate (1, 2, 2, 4). Município sem avaliação fica sem posição."""
    primeira: dict[float, int] = {}
    for n, v in enumerate(sorted((v for v in indices.values() if v is not None), reverse=True), 1):
        primeira.setdefault(v, n)
    return {k: primeira[v] for k, v in indices.items() if v is not None}


async def _resultados(db: AsyncSession, uf: str) -> dict[str, dict[str, list[dict]]]:
    """{quadrimestre: {ibge6: componentes}}. Só a coluna usada no índice: estados grandes têm milhares de linhas."""
    saida: dict[str, dict[str, list[dict]]] = {}
    for q, ibge6, comp in await db.execute(select(
            RadarApsResultado.quadrimestre, RadarApsResultado.ibge6, RadarApsResultado.componentes).where(
            RadarApsResultado.uf == uf, RadarApsResultado.ativa.is_(True))):
        saida.setdefault(q, {})[ibge6] = comp
    return saida


async def _situacao(db: AsyncSession, uf: str) -> dict:
    ult, ok = await coleta.ultima_coleta(db, uf), await coleta.ultima_coleta(db, uf, so_sucesso=True)
    iso = lambda c: c.concluido_em.isoformat() + "Z" if c and c.concluido_em else None  # noqa: E731
    return {"ultima_atualizacao": iso(ok), "ultima_tentativa": iso(ult),
            "ultima_tentativa_falhou": bool(ult and not ult.sucesso)}


async def ranking(db: AsyncSession, uf: str, ibge_sessao: str, quadrimestre: str | None = None,
                  recorte: str = "geral", filtro_porte: str | None = None, regiao: str | None = None,
                  regiao_saude: str | None = None, macro: str | None = None) -> dict:
    res = await _resultados(db, uf)
    quads = sorted(res, reverse=True)
    base = {"uf": uf, "uf_nome": coleta.NOME_UF.get(uf, uf),
            "ufs": [{"id": u, "nome": coleta.NOME_UF[u]} for u in coleta.ufs_habilitadas()], "recorte": recorte, "recortes": [{"id": k, "nome": v[0]} for k, v in RECORTES.items()],
            "portes": [{"id": k, "nome": v[0]} for k, v in PORTES.items()],
            "quadrimestres": [{"id": q, "nome": rotulo_quadrimestre(q)} for q in quads],
            "metodologia_versao": VERSAO_METODOLOGIA, **await _situacao(db, uf)}
    if not quads:
        return {**base, "situacao_dado": "nao_disponivel", "municipios": [], "regioes": [], "regioes_saude": [],
                "macros": [], "quadrimestre": None}
    q = quadrimestre if quadrimestre in res else quads[0]
    i = quads.index(q)
    anterior = quads[i + 1] if i + 1 < len(quads) else None
    muns = (await db.execute(select(RadarApsMunicipio).where(RadarApsMunicipio.uf == uf))).scalars().all()
    saude = {x.ibge6: x for x in (await db.execute(
        select(RadarApsRegiaoSaude).where(RadarApsRegiaoSaude.uf == uf))).scalars()}
    vazio = {**dict.fromkeys(CLASSES, 0), "avaliacoes": 0, "indice": None}

    def do_quad(qd: str | None) -> dict[str, dict]:
        r = res.get(qd, {}) if qd else {}
        return {m.ibge6: calcular(r[m.ibge6], recorte) if m.ibge6 in r else vazio for m in muns}

    atual, ant = do_quad(q), do_quad(anterior)
    pos = posicoes({k: v["indice"] for k, v in atual.items()})
    pos_ant = posicoes({k: v["indice"] for k, v in ant.items()})
    filtrados = [m for m in muns if (not filtro_porte or porte(m.populacao) == filtro_porte)
                 and (not regiao or m.regiao_imediata == regiao)
                 and (not regiao_saude or (m.ibge6 in saude and saude[m.ibge6].regiao_co == regiao_saude))
                 and (not macro or (m.ibge6 in saude and saude[m.ibge6].macro_co == macro))]
    pos_f = posicoes({m.ibge6: atual[m.ibge6]["indice"] for m in filtrados})
    linhas = [{
        "ibge": m.ibge7, "nome": m.nome, "regiao_imediata": m.regiao_imediata,
        "regiao_intermediaria": m.regiao_intermediaria, "populacao": m.populacao, "populacao_ano": m.populacao_ano,
        "regiao_saude": saude[m.ibge6].regiao_nome if m.ibge6 in saude else None,
        "porte": porte(m.populacao), **atual[m.ibge6], "posicao": pos_f.get(m.ibge6), "posicao_uf": pos.get(m.ibge6),
        "indice_anterior": ant[m.ibge6]["indice"], "posicao_uf_anterior": pos_ant.get(m.ibge6),
        "do_usuario": m.ibge7 == ibge_sessao} for m in filtrados]
    linhas.sort(key=lambda x: (x["posicao"] is None, x["posicao"] or 0, x["nome"]))
    com_indice = [x["indice"] for x in linhas if x["indice"] is not None]
    return {**base, "situacao_dado": "oficial_publicado", "quadrimestre": q, "quadrimestre_anterior": anterior,
            "regioes": sorted({m.regiao_imediata for m in muns if m.regiao_imediata}),
            "regioes_saude": [{"id": i, "nome": n, "macro": mc} for i, n, mc in sorted(
                {(x.regiao_co, x.regiao_nome, x.macro_co) for x in saude.values()}, key=lambda x: x[1])],
            "macros": [{"id": i, "nome": n} for i, n in sorted(
                {(x.macro_co, x.macro_nome) for x in saude.values()}, key=lambda x: x[1])],
            "municipios": linhas, "total_uf": len(muns), "avaliados_uf": len(pos),
            "mediana": round(median(com_indice), 1) if com_indice else None}


async def municipio(db: AsyncSession, ibge7: str) -> dict | None:
    """Histórico do município por recorte (índice e posição na UF) e indicadores do quadrimestre mais recente."""
    m = (await db.execute(select(RadarApsMunicipio).where(RadarApsMunicipio.ibge7 == ibge7))).scalar_one_or_none()
    if m is None:
        return None
    res = await _resultados(db, m.uf)
    hist = []
    for q in sorted(res):
        linha = {"quadrimestre": q, "nome": rotulo_quadrimestre(q), "recortes": {}}
        for rec in RECORTES:
            todos = {k: calcular(r, rec) for k, r in res[q].items()}
            ind = {k: v["indice"] for k, v in todos.items()}
            validos = [v for v in ind.values() if v is not None]
            linha["recortes"][rec] = {
                **todos.get(m.ibge6, calcular([], rec)), "posicao_uf": posicoes(ind).get(m.ibge6),
                "avaliados_uf": len(validos), "mediana_uf": round(median(validos), 1) if validos else None}
        hist.append(linha)
    com_dado = [q for q in sorted(res, reverse=True) if m.ibge6 in res[q]]
    ult = (await db.execute(select(RadarApsResultado).where(
        RadarApsResultado.ibge6 == m.ibge6, RadarApsResultado.quadrimestre == com_dado[0],
        RadarApsResultado.ativa.is_(True)))).scalar_one() if com_dado else None
    saude = await db.get(RadarApsRegiaoSaude, m.ibge6)
    return {"ibge": m.ibge7, "nome": m.nome, "uf": m.uf, "populacao": m.populacao, "populacao_ano": m.populacao_ano,
            "regiao_imediata": m.regiao_imediata,
            "regiao_saude": saude.regiao_nome if saude else None, "macrorregiao": saude.macro_nome if saude else None, "historico": hist,
            "quadrimestre": com_dado[0] if com_dado else None,
            "componentes": ult.componentes if ult else [], "indicadores": ult.indicadores if ult else [],
            "dimensoes": ult.dimensoes if ult else []}


async def malha(db: AsyncSession, uf: str) -> dict | None:
    m = await db.get(RadarApsMalha, uf)
    return m.geojson if m else None


def metodologia() -> dict:
    escalas = []
    for (origem, equipe), prefixo in TABELA.items():
        v, norma = _valores(prefixo)
        escalas.append({"componente": "Vínculo e acompanhamento" if origem == "CVAT" else "Qualidade", "equipe": equipe,
                        "valores": v, "pontos": {c: round(100 * ESCALA[(origem, equipe)][c], 1) for c in CLASSES},
                        "norma": norma})
    return {
        "versao": VERSAO_METODOLOGIA, "nome": "Índice ERSUS360 de Desempenho",
        "aviso": ("Metodologia própria do ERSUS360. Não é nota, classificação ou ranking do Ministério da Saúde, "
                  "não é percentual de produção ou de população atendida e não é o valor pago ao município."),
        "passos": [
            "O SIAPS publica quantas equipes do município ficaram em Ótimo, Bom, Suficiente e Regular no quadrimestre.",
            "Cada avaliação vale a fração do valor máximo da tabela da portaria que a classificação alcança.",
            "O índice é a média dessas frações, de 0 a 100. Cada avaliação de equipe tem o mesmo peso.",
            "Municípios com o mesmo índice ocupam a mesma posição. Sem equipe avaliada, não há índice nem posição.",
            "A mesma escala é usada em todos os quadrimestres, para o histórico ser comparável."],
        "limites": [
            "Município com poucas equipes varia muito de posição quando uma única equipe muda de classificação.",
            "A área pública do SIAPS não separa eSB por modalidade, eAP por carga horária nem eMulti por tipo: a escala "
            "usa a eSB 40h modalidade I, a eAP 30h e a eMulti ampliada.",
            "As equipes prisionais (eAPP) ficam fora do índice: não há tabela de valores cadastrada para elas.",
            "O vínculo da eSFR não é publicado na área pública do SIAPS.",
            "A região e a macrorregião de saúde são as do Portal de Dados Abertos do SUS, que não informa a data da divisão.",
            "O índice do estado junta as avaliações de todas as equipes, então municípios com mais equipes pesam mais."],
        "escalas": escalas,
        "fontes": [{"nome": "SIAPS — Relatórios Públicos (Ministério da Saúde)", "url": "https://siaps.saude.gov.br/publico"},
                   {"nome": "Portal de Dados Abertos do SUS — macrorregião e região de saúde",
                    "url": "https://apidadosabertos.saude.gov.br/v1/"},
                   {"nome": "IBGE — localidades, estimativa de população (tabela 6579) e malha municipal",
                    "url": "https://servicodados.ibge.gov.br/api/docs"}],
    }


async def analise(db: AsyncSession, uf: str, ibge_sessao: str, quadrimestre: str | None = None) -> dict:
    """Análise de todos os municípios do estado num quadrimestre: índice e posição em cada recorte, comparação com a
    mediana, variação e ponto de atenção de cada um, e os indicadores do estado com mais equipes em Regular.
    Só dado público agregado do SIAPS: não identifica equipe nem pessoa."""
    res = await _resultados(db, uf)
    quads = sorted(res, reverse=True)
    base = {"uf": uf, "uf_nome": coleta.NOME_UF.get(uf, uf),
            "ufs": [{"id": u, "nome": coleta.NOME_UF[u]} for u in coleta.ufs_habilitadas()],
            "recortes": [{"id": k, "nome": v[0]} for k, v in RECORTES.items()],
            "quadrimestres": [{"id": q, "nome": rotulo_quadrimestre(q)} for q in quads], **await _situacao(db, uf)}
    if not quads:
        return {**base, "situacao_dado": "nao_disponivel", "quadrimestre": None, "municipios": [], "indicadores": []}
    q = quadrimestre if quadrimestre in res else quads[0]
    i = quads.index(q)
    anterior = quads[i + 1] if i + 1 < len(quads) else None
    muns = (await db.execute(select(RadarApsMunicipio).where(RadarApsMunicipio.uf == uf))).scalars().all()
    saude = {x.ibge6: x for x in (await db.execute(
        select(RadarApsRegiaoSaude).where(RadarApsRegiaoSaude.uf == uf))).scalars()}
    atual, ant = res[q], res.get(anterior, {}) if anterior else {}

    por_rec, medianas = {}, {}
    for rec in RECORTES:
        ind = {m.ibge6: calcular(atual[m.ibge6], rec) if m.ibge6 in atual else None for m in muns}
        idx = {k: v["indice"] if v else None for k, v in ind.items()}
        validos = [v for v in idx.values() if v is not None]
        medianas[rec] = round(median(validos), 1) if validos else None
        idx_ant = {m.ibge6: calcular(ant[m.ibge6], rec)["indice"] if m.ibge6 in ant else None for m in muns}
        por_rec[rec] = (ind, posicoes(idx), idx_ant, posicoes(idx_ant))

    indicadores = {r.ibge6: r.indicadores or [] for r in (await db.execute(select(RadarApsResultado).where(
        RadarApsResultado.uf == uf, RadarApsResultado.quadrimestre == q, RadarApsResultado.ativa.is_(True)))).scalars()}
    estado: dict[tuple, dict] = {}
    linhas = []
    for m in muns:
        recs = {}
        for rec, (ind, pos, idx_ant, pos_ant) in por_rec.items():
            v = ind[m.ibge6]
            recs[rec] = {"indice": v["indice"] if v else None, "avaliacoes": v["avaliacoes"] if v else 0,
                         "posicao_uf": pos.get(m.ibge6), "indice_anterior": idx_ant[m.ibge6],
                         "posicao_uf_anterior": pos_ant.get(m.ibge6)}
        g = por_rec["geral"][0][m.ibge6]
        # recorte mais distante abaixo da mediana do estado
        abaixo = sorted(((medianas[r] - x["indice"], r) for r, x in recs.items()
                         if r != "geral" and x["indice"] is not None and medianas[r] is not None and x["indice"] < medianas[r]),
                        reverse=True)
        pior = None
        for it in indicadores.get(m.ibge6, []):
            tot = sum(it[c] for c in CLASSES)
            chave = (it["co"], it["equipe"])
            e = estado.setdefault(chave, {"co": it["co"], "nome": it["nome"], "equipe": it["equipe"],
                                          **dict.fromkeys(CLASSES, 0), "municipios": 0, "municipios_com_regular": 0})
            for c in CLASSES:
                e[c] += it[c]
            if tot:
                e["municipios"] += 1
                e["municipios_com_regular"] += 1 if it["regular"] else 0
            if tot and it["regular"] + it["suficiente"]:
                peso = ((it["regular"] * 2 + it["suficiente"]) / tot, it["regular"])
                if pior is None or peso > pior[0]:
                    pior = (peso, {"nome": it["nome"], "equipe": it["equipe"], "regular": it["regular"],
                                   "suficiente": it["suficiente"], "total": tot})
        linhas.append({
            "ibge": m.ibge7, "nome": m.nome, "populacao": m.populacao, "porte": porte(m.populacao),
            "regiao_saude": saude[m.ibge6].regiao_nome if m.ibge6 in saude else None,
            "do_usuario": m.ibge7 == ibge_sessao, "recortes": recs,
            "regular": g["regular"] if g else 0, "avaliacoes": g["avaliacoes"] if g else 0,
            "abaixo_da_mediana": [r for _d, r in abaixo], "ponto_de_atencao": pior[1] if pior else None})
    linhas.sort(key=lambda x: (x["recortes"]["geral"]["posicao_uf"] is None, x["recortes"]["geral"]["posicao_uf"] or 0, x["nome"]))

    geral = [x["recortes"]["geral"] for x in linhas]
    var = [x["indice"] - x["indice_anterior"] for x in geral if x["indice"] is not None and x["indice_anterior"] is not None]
    ind_estado = []
    for e in estado.values():
        tot = sum(e[c] for c in CLASSES)
        if tot:
            ind_estado.append({**e, "avaliacoes": tot, "pct_regular": round(100 * e["regular"] / tot, 1),
                               "pct_abaixo_de_bom": round(100 * (e["regular"] + e["suficiente"]) / tot, 1)})
    ind_estado.sort(key=lambda x: (-x["pct_abaixo_de_bom"], -x["regular"], x["co"]))
    return {**base, "situacao_dado": "oficial_publicado", "quadrimestre": q, "quadrimestre_anterior": anterior,
            "medianas": medianas, "municipios": linhas, "indicadores": ind_estado,
            "resumo": {"total": len(linhas), "avaliados": sum(1 for x in geral if x["indice"] is not None),
                       "abaixo_da_mediana": sum(1 for x in geral if x["indice"] is not None and medianas["geral"] is not None
                                                and x["indice"] < medianas["geral"]),
                       "melhoraram": sum(1 for v in var if v > 0), "pioraram": sum(1 for v in var if v < 0),
                       "com_regular": sum(1 for x in linhas if x["regular"])}}
