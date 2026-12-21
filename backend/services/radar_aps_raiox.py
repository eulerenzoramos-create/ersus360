"""
Radar APS — análise do estado (regiões de saúde, comparação com o Brasil) e raio-x de cada município.

Só lê as tabelas radar_aps_* (resultado público e agregado do SIAPS, IBGE e regiões de saúde). Nada identifica
equipe ou pessoa. O índice é o do ERSUS360 (services/radar_aps.py): fração do valor máximo da portaria que cada
classificação alcança, média de 0 a 100. Não é nota do Ministério da Saúde.

No indicador, a mesma escala do componente a que ele pertence (Qualidade do tipo de equipe; dimensões do vínculo
na escala do vínculo). Indicador de equipe sem tabela de valores na escala (eAPP) mostra só as contagens.
"""
from __future__ import annotations

from statistics import median

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.radar_aps import RadarApsMunicipio, RadarApsRegiaoSaude, RadarApsResultado
from services import radar_aps as radar
from services import radar_aps_coleta as coleta
from services import radar_aps_nacional as nacional
from services.siaps_publico import rotulo_quadrimestre

CLASSES = radar.CLASSES
RECS = tuple(radar.RECORTES)


def _bom_otimo(c: dict) -> float | None:
    n = sum(c[k] for k in CLASSES)
    return round(100 * (c["otimo"] + c["bom"]) / n, 1) if n else None


def _indice_item(it: dict, origem: str) -> float | None:
    esc = radar.ESCALA.get((origem, it["equipe"]))
    n = sum(it[c] for c in CLASSES)
    return round(100 * sum(it[c] * esc[c] for c in CLASSES) / n, 1) if esc and n else None


def _rotulo(i: dict) -> str:
    """Nome do indicador com a equipe, sem repetir a sigla quando o nome já a traz."""
    return i["nome"] if f"({i['equipe']})" in i["nome"] else f"{i['nome']} ({i['equipe']})"


def _mil(v: int | None) -> str:
    return f"{v:,}".replace(",", ".") if v is not None else "—"


def _var(a: float | None, b: float | None) -> float | None:
    return round(a - b, 1) if a is not None and b is not None else None


async def _brasil(db: AsyncSession, quad: str, recorte: str) -> dict:
    """Posições no conjunto de estados coletados (Brasil, quando as 27 UFs estão no Radar) e por porte."""
    ufs = coleta.ufs_habilitadas()
    calc = await nacional._calculado(db, ufs, quad, recorte)
    ind = {k: nacional._indice(v) for k, (_u, v) in calc["municipios"].items()}
    pops = dict((await db.execute(select(RadarApsMunicipio.ibge6, RadarApsMunicipio.populacao).where(
        RadarApsMunicipio.uf.in_(ufs)))).tuples().all())
    portes: dict[str | None, dict] = {}
    for k, v in ind.items():
        portes.setdefault(radar.porte(pops.get(k)), {})[k] = v
    soma = list(calc["estados"].values())
    tot = {c: sum(e[c] for e in soma) for c in CLASSES}
    n = sum(tot.values())
    # índice do país: soma ponderada dos estados (cada estado já é média sobre as suas avaliações)
    idx = round(sum(e["indice"] * e["avaliacoes"] for e in soma if e["indice"] is not None) / n, 1) if n else None
    return {"pos": radar.posicoes(ind), "total": sum(1 for v in ind.values() if v is not None),
            "pos_porte": {p: radar.posicoes(g) for p, g in portes.items()},
            "total_porte": {p: sum(1 for v in g.values() if v is not None) for p, g in portes.items()},
            "estados": calc["estados"], "pos_estados": radar.posicoes({u: e["indice"] for u, e in calc["estados"].items()}),
            "indice": idx, "avaliacoes": n, "bom_otimo": _bom_otimo(tot) if n else None,
            "estados_com_dado": len(calc["estados"]), "completo": len(calc["estados"]) == len(coleta.COD_UF)}


def _grupos(muns, saude: dict, atual: dict, ant: dict, campo_id: str, campo_nome: str) -> tuple[list[dict], dict]:
    """Ranking de regiões (ou macrorregiões) de saúde: índice sobre a soma das avaliações de todos os municípios."""
    grupos: dict[str, dict] = {}
    for m in muns:
        s = saude.get(m.ibge6)
        if not s:
            continue
        g = grupos.setdefault(getattr(s, campo_id), {"id": getattr(s, campo_id), "nome": getattr(s, campo_nome),
                                                     "comp": [], "comp_ant": [], "muns": {}})
        g["comp"] += atual.get(m.ibge6, [])
        g["comp_ant"] += ant.get(m.ibge6, [])
        g["muns"][m.ibge6] = (m.nome, m.ibge7, radar.calcular(atual[m.ibge6])["indice"] if m.ibge6 in atual else None)
    linhas, pos_mun = [], {}
    for g in grupos.values():
        c, ca = radar.calcular(g["comp"]), radar.calcular(g["comp_ant"])
        val = {k: v[2] for k, v in g["muns"].items()}
        p = radar.posicoes(val)
        pos_mun.update({k: (p.get(k), len(p), g["id"]) for k in g["muns"]})
        ordem = sorted((v for v in g["muns"].items() if v[1][2] is not None), key=lambda x: -x[1][2])
        validos = [v for v in val.values() if v is not None]
        linhas.append({"id": g["id"], "nome": g["nome"], "municipios": len(g["muns"]), "avaliados": len(validos),
                       "indice": c["indice"], "indice_anterior": ca["indice"], "variacao": _var(c["indice"], ca["indice"]),
                       "avaliacoes": c["avaliacoes"], "bom_otimo": _bom_otimo(c),
                       "mediana": round(median(validos), 1) if validos else None,
                       "lider": {"nome": ordem[0][1][0], "ibge": ordem[0][1][1], "indice": ordem[0][1][2]} if ordem else None,
                       "ultimo": {"nome": ordem[-1][1][0], "ibge": ordem[-1][1][1], "indice": ordem[-1][1][2]} if len(ordem) > 1 else None})
    pos = radar.posicoes({x["id"]: x["indice"] for x in linhas})
    for x in linhas:
        x["posicao"] = pos.get(x["id"])
    linhas.sort(key=lambda x: (x["posicao"] is None, x["posicao"] or 0, x["nome"]))
    return linhas, pos_mun


async def estado(db: AsyncSession, uf: str, ibge_sessao: str, quadrimestre: str | None = None) -> dict:
    """Análise de todos os municípios do estado + painel do estado, regiões e macrorregiões de saúde e Brasil."""
    a = await radar.analise(db, uf, ibge_sessao, quadrimestre)
    if a["situacao_dado"] != "oficial_publicado":
        return {**a, "estado": None, "regioes_saude": [], "macrorregioes": [], "brasil": None}
    q, qa = a["quadrimestre"], a["quadrimestre_anterior"]
    res = await radar._resultados(db, uf)
    atual, ant = res[q], res.get(qa, {}) if qa else {}
    muns = (await db.execute(select(RadarApsMunicipio).where(RadarApsMunicipio.uf == uf))).scalars().all()
    saude = {x.ibge6: x for x in (await db.execute(
        select(RadarApsRegiaoSaude).where(RadarApsRegiaoSaude.uf == uf))).scalars()}

    todos = [c for v in atual.values() for c in v]
    todos_ant = [c for v in ant.values() for c in v]
    br = {r: await _brasil(db, q, r) for r in RECS}
    est = {}
    for r in RECS:
        c, ca = radar.calcular(todos, r), radar.calcular(todos_ant, r)
        b = br[r]
        est[r] = {"indice": c["indice"], "indice_anterior": ca["indice"], "variacao": _var(c["indice"], ca["indice"]),
                  "avaliacoes": c["avaliacoes"], "bom_otimo": _bom_otimo(c), "mediana": a["medianas"][r],
                  "brasil": b["indice"], "diferenca_brasil": _var(c["indice"], b["indice"]),
                  "posicao_entre_estados": b["pos_estados"].get(uf), "estados": len(b["pos_estados"]),
                  **{k: c[k] for k in CLASSES}}

    regioes, pos_reg = _grupos(muns, saude, atual, ant, "regiao_co", "regiao_nome")
    macros, pos_mac = _grupos(muns, saude, atual, ant, "macro_co", "macro_nome")
    g = br["geral"]
    por6 = {m.ibge7: m for m in muns}
    for x in a["municipios"]:
        m = por6[x["ibge"]]
        pr, pm = pos_reg.get(m.ibge6), pos_mac.get(m.ibge6)
        pt = radar.porte(m.populacao)
        x.update({"regiao_saude_id": pr[2] if pr else None, "posicao_regiao": pr[0] if pr else None, "total_regiao": pr[1] if pr else None,
                  "macro_id": pm[2] if pm else None, "macrorregiao": saude[m.ibge6].macro_nome if m.ibge6 in saude else None,
                  "posicao_macro": pm[0] if pm else None, "total_macro": pm[1] if pm else None,
                  "posicao_brasil": g["pos"].get(m.ibge6), "total_brasil": g["total"],
                  "posicao_porte_brasil": g["pos_porte"].get(pt, {}).get(m.ibge6), "total_porte_brasil": g["total_porte"].get(pt)})
    return {**a, "estado": est, "regioes_saude": regioes, "macrorregioes": macros,
            "brasil": {"indice": g["indice"], "avaliacoes": g["avaliacoes"], "bom_otimo": g["bom_otimo"],
                       "municipios": g["total"], "estados_com_dado": g["estados_com_dado"], "completo": g["completo"]}}

def _subir(componentes: list[dict], passos: int, so: str | None = None, ate_bom: bool = False) -> list[dict]:
    """Cópia das contagens com as equipes subindo `passos` faixas (ou só até Bom). `so` limita a um recorte."""
    ordem = list(reversed(CLASSES))          # regular, suficiente, bom, otimo
    chaves = radar.RECORTES[so][1] if so else None
    saida = []
    for c in componentes:
        if chaves is not None and (c["origem"], c["equipe"]) not in chaves:
            saida.append(c)
            continue
        novo = {**c, **dict.fromkeys(CLASSES, 0)}
        for n, cl in enumerate(ordem):
            alvo = max(n, ordem.index("bom")) if ate_bom else min(n + passos, len(ordem) - 1)
            novo[ordem[alvo]] += c[cl]
        saida.append(novo)
    return saida


async def _cenarios(db: AsyncSession, m, meu_comp: list[dict], est: dict, q: str, linha: dict) -> list[dict]:
    """Simulações: o município muda, os outros ficam onde estão. Estimativa, não previsão."""
    res = await radar._resultados(db, m.uf)
    outros = {k: radar.calcular(v)["indice"] for k, v in res[q].items() if k != m.ibge6}
    ufs = coleta.ufs_habilitadas()
    calc = await nacional._calculado(db, ufs, q, "geral")
    outros_br = {k: nacional._indice(v) for k, (_u, v) in calc["municipios"].items() if k != m.ibge6}
    regiao = {x["ibge"] for x in est["municipios"] if x["regiao_saude_id"] and x["regiao_saude_id"] == linha["regiao_saude_id"]}
    seis = {x["ibge"][:6] for x in est["municipios"] if x["ibge"] in regiao}

    def posicao(base: dict, v: float | None) -> int | None:
        return radar.posicoes({**base, m.ibge6: v}).get(m.ibge6) if v is not None else None
    atual = radar.calcular(meu_comp)["indice"]
    lista = [("ate_bom", "Todas as equipes abaixo de Bom chegam a Bom", _subir(meu_comp, 0, ate_bom=True)),
             ("uma", "Todas as equipes sobem uma faixa", _subir(meu_comp, 1)),
             ("duas", "Todas as equipes sobem duas faixas", _subir(meu_comp, 2))]
    lista += [(f"so_{r}", f"Só {radar.RECORTES[r][0]} sobe uma faixa", _subir(meu_comp, 1, r))
              for r in RECS if r != "geral" and radar.calcular(meu_comp, r)["avaliacoes"]]
    total_uf = sum(1 for x in est["municipios"] if x["recortes"]["geral"]["indice"] is not None)
    saida = []
    for id_, nome, comp in lista:
        v = radar.calcular(comp)["indice"]
        saida.append({"id": id_, "nome": nome, "indice": v, "ganho": _var(v, atual),
                      "posicao_uf": posicao(outros, v), "total_uf": total_uf,
                      "posicao_regiao": posicao({k: outros[k] for k in seis if k in outros}, v) if seis else None,
                      "posicao_brasil": posicao(outros_br, v) if outros_br else None,
                      "componentes": {r: radar.calcular(comp, r)["indice"] for r in RECS}})
    return saida


async def raiox(db: AsyncSession, ibge7: str, quadrimestre: str | None = None) -> dict | None:
    """Raio-x de um município: posições, componentes, cada indicador com a posição no estado, pontos que faltam,
    destaques, vizinhos no ranking e um texto de leitura. Só dado público agregado."""
    m = (await db.execute(select(RadarApsMunicipio).where(RadarApsMunicipio.ibge7 == ibge7))).scalar_one_or_none()
    if m is None:
        return None
    est = await estado(db, m.uf, "", quadrimestre)
    hist = await radar.municipio(db, ibge7)
    base = {"ibge": m.ibge7, "nome": m.nome, "uf": m.uf, "uf_nome": coleta.NOME_UF.get(m.uf, m.uf), "populacao": m.populacao,
            "populacao_ano": m.populacao_ano, "porte": radar.porte(m.populacao),
            "porte_nome": radar.PORTES[radar.porte(m.populacao)][0] if m.populacao is not None else None,
            "quadrimestres": est["quadrimestres"], "historico": hist["historico"] if hist else []}
    linha = next((x for x in est["municipios"] if x["ibge"] == ibge7), None)
    if est["situacao_dado"] != "oficial_publicado" or linha is None or linha["recortes"]["geral"]["indice"] is None:
        return {**base, "situacao_dado": "nao_disponivel", "quadrimestre": est.get("quadrimestre")}
    q, qa = est["quadrimestre"], est["quadrimestre_anterior"]
    rows = {r.ibge6: r for r in (await db.execute(select(RadarApsResultado).where(
        RadarApsResultado.uf == m.uf, RadarApsResultado.quadrimestre == q, RadarApsResultado.ativa.is_(True)))).scalars()}
    meu = rows[m.ibge6]
    br = {r: await _brasil(db, q, r) for r in RECS}

    # índice de cada indicador em todos os municípios do estado → posição no estado
    def itens(r, campo: str, origem_de) -> dict[tuple, float | None]:
        return {(i["co"], i["equipe"]): _indice_item(i, origem_de(i)) for i in (getattr(r, campo) or [])}
    origem_ind = lambda i: "QUALIDADE"  # noqa: E731
    origem_dim = lambda i: "CVAT"  # noqa: E731
    por_chave: dict[tuple, dict[str, float | None]] = {}
    for k6, r in rows.items():
        for ch, v in {**{("I",) + c: v for c, v in itens(r, "indicadores", origem_ind).items()},
                      **{("D",) + c: v for c, v in itens(r, "dimensoes", origem_dim).items()}}.items():
            por_chave.setdefault(ch, {})[k6] = v

    def detalhar(lista: list[dict], tipo: str, origem: str) -> list[dict]:
        saida = []
        for i in lista:
            ch = (tipo, i["co"], i["equipe"])
            p = radar.posicoes(por_chave.get(ch, {}))
            tot = sum(i[c] for c in CLASSES)
            meu_v = por_chave.get(ch, {}).get(m.ibge6)
            empate = sum(1 for v in por_chave.get(ch, {}).values() if v is not None and v == meu_v) if meu_v is not None else 0
            saida.append({"co": i["co"], "nome": i["nome"], "equipe": i["equipe"], **{c: i[c] for c in CLASSES}, "empatados": empate,
                          "avaliacoes": tot, "indice": _indice_item(i, origem), "posicao_uf": p.get(m.ibge6),
                          "total_uf": len(p), "abaixo_de_bom": i["suficiente"] + i["regular"]})
        return saida
    indicadores = detalhar(meu.indicadores or [], "I", "QUALIDADE")
    dimensoes = detalhar(meu.dimensoes or [], "D", "CVAT")
    todos_ind = dimensoes + indicadores

    comps = []
    for r in RECS:
        x = linha["recortes"][r]
        c = radar.calcular(meu.componentes, r)
        comps.append({"id": r, "nome": radar.RECORTES[r][0], **x, **{k: c[k] for k in CLASSES},
                      "variacao": _var(x["indice"], x["indice_anterior"]), "mediana_uf": est["medianas"][r],
                      "estado": est["estado"][r]["indice"], "brasil": br[r]["indice"],
                      "posicao_brasil": br[r]["pos"].get(m.ibge6), "total_brasil": br[r]["total"],
                      "total_uf": sum(1 for y in est["municipios"] if y["recortes"][r]["indice"] is not None)})
    g = next(c for c in comps if c["id"] == "geral")
    validos = [c for c in comps if c["id"] != "geral" and c["indice"] is not None]

    faltam = sorted((i for i in todos_ind if i["abaixo_de_bom"]), key=lambda i: (-i["abaixo_de_bom"], -i["regular"], i["co"]))[:5]
    destaques = []
    for i in todos_ind:
        if i["posicao_uf"] and i["indice"] is not None and i["posicao_uf"] <= max(1, round(i["total_uf"] * 0.1)):
            junto = f", empatado com mais {i['empatados'] - 1}" if i["empatados"] > 1 else ""
            destaques.append({"tipo": "posicao", "texto": f"{i['posicao_uf']}º de {i['total_uf']} em {est['uf_nome']}{junto}: {_rotulo(i)}"})
    todos_otimo = [i for i in todos_ind if i["avaliacoes"] and i["otimo"] == i["avaliacoes"]]
    if todos_otimo:
        destaques.append({"tipo": "otimo", "texto": f"{len(todos_otimo)} indicador(es) com todas as equipes em Ótimo: "
                          + "; ".join(_rotulo(i) for i in todos_otimo[:6]) + ("…" if len(todos_otimo) > 6 else "")})
    seguidos = 0
    for h in reversed(base["historico"]):
        r = h["recortes"]["geral"]
        if r["indice"] is not None and r["mediana_uf"] is not None and r["indice"] >= r["mediana_uf"]:
            seguidos += 1
        else:
            break
    if seguidos >= 2:
        destaques.append({"tipo": "serie", "texto": f"{seguidos} quadrimestres seguidos com índice geral igual ou acima da mediana do estado"})

    ordem = [x for x in est["municipios"] if x["recortes"]["geral"]["posicao_uf"]]
    k = next(n for n, x in enumerate(ordem) if x["ibge"] == ibge7)
    vizinhos = [{"nome": x["nome"], "ibge": x["ibge"], "posicao": x["recortes"]["geral"]["posicao_uf"],
                 "indice": x["recortes"]["geral"]["indice"], "do_municipio": x["ibge"] == ibge7}
                for x in ordem[max(0, k - 2):k + 3]]
    reg = next((r for r in est["regioes_saude"] if r["id"] == linha["regiao_saude_id"]), None)

    # leitura em texto, só com os números acima
    n1 = lambda v: f"{v:.1f}".replace(".", ",")  # noqa: E731
    e, b = est["estado"]["geral"], br["geral"]
    textos = [f"No {rotulo_quadrimestre(q)}, {m.nome} ficou em {g['posicao_uf']}º entre {g['total_uf']} municípios avaliados de "
              f"{est['uf_nome']}, com índice geral {n1(g['indice'])}"
              + (f" ({'acima' if g['indice'] >= e['indice'] else 'abaixo'} do estado, {n1(e['indice'])})" if e["indice"] is not None else "")
              + (f"; entre os {_mil(b['total'])} municípios {'do Brasil' if b['completo'] else 'do Radar'}, ficou em {_mil(g['posicao_brasil'])}º" if g["posicao_brasil"] else "") + "."]
    if g["variacao"] is not None:
        textos.append(f"Em relação ao {rotulo_quadrimestre(qa)}, o índice {'subiu' if g['variacao'] > 0 else 'caiu' if g['variacao'] < 0 else 'ficou igual'}"
                      + (f" {n1(abs(g['variacao']))} ponto(s)" if g["variacao"] else "") + ".")
    if validos:
        forte, fraco = max(validos, key=lambda c: c["indice"]), min(validos, key=lambda c: c["indice"])
        if forte["indice"] == fraco["indice"]:
            textos.append(f"Todos os componentes avaliados estão com índice {n1(forte['indice'])}.")
        else:
            textos.append(f"O componente mais forte é {forte['nome']} ({n1(forte['indice'])}) e o mais fraco, {fraco['nome']} "
                          f"({n1(fraco['indice'])}): é no mais fraco que cada equipe que sobe de faixa pesa mais.")
    bo = _bom_otimo(g)
    if bo is not None:
        textos.append(f"Foram {g['avaliacoes']} avaliações de equipe; {n1(bo)}% em Bom ou Ótimo"
                      + (f" (no estado, {n1(e['bom_otimo'])}%)." if e["bom_otimo"] is not None else "."))
    if faltam:
        textos.append("Onde há mais equipes abaixo de Bom: " + "; ".join(
            f"{_rotulo(i)}, {i['abaixo_de_bom']} equipe(s)" for i in faltam[:3]) + ".")
    if reg and linha["posicao_regiao"]:
        textos.append(f"Na região de saúde {reg['nome']}, está em {linha['posicao_regiao']}º de {linha['total_regiao']}"
                      + (f"; na macrorregião {linha['macrorregiao']}, em {linha['posicao_macro']}º de {linha['total_macro']}" if linha["posicao_macro"] else "") + ".")

    cenarios = await _cenarios(db, m, meu.componentes, est, q, linha)
    return {**base, "situacao_dado": "oficial_publicado", "quadrimestre": q, "quadrimestre_anterior": qa,
            "cenarios": cenarios, "geral": {**g, "bom_otimo": bo},
            "posicoes": {"brasil": [g["posicao_brasil"], g["total_brasil"]], "estado": [g["posicao_uf"], g["total_uf"]],
                         "porte_brasil": [linha["posicao_porte_brasil"], linha["total_porte_brasil"]],
                         "regiao_saude": [linha["posicao_regiao"], linha["total_regiao"]],
                         "macrorregiao": [linha["posicao_macro"], linha["total_macro"]]},
            "brasil_completo": br["geral"]["completo"], "estados_no_radar": br["geral"]["estados_com_dado"],
            "regiao_saude": reg["nome"] if reg else None, "macrorregiao": linha["macrorregiao"],
            "componentes": comps, "indicadores": indicadores, "dimensoes": dimensoes, "pontos_que_faltam": faltam,
            "destaques": destaques, "vizinhos": vizinhos, "texto": textos}
