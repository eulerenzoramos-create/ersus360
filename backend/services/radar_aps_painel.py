"""
Radar APS — painel do município e ficha por equipe (área restrita, sempre o município da sessão).

Só reúne o que os outros módulos já guardam de fonte oficial; nenhuma nota é recalculada:
  • SIAPS, área logada (captura feita pelo gestor): nota, classificação, NM, DN, peso e conceito por equipe;
  • SIAPS, relatório CVAT importado: cadastradas, acompanhadas e vinculadas no mês;
  • CNES, API pública: composição da equipe;  • e-Gestor, API pública: situação de pagamento por parcela;
  • Radar (tabelas públicas): índice e posição no estado.
LGPD: não devolve nome, CNS ou CPF. Profissional aparece só como ocupação, carga horária e data de entrada.
"""
from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.egestor_pagamento import EgestorPagamentoComponente, EgestorValidacaoEquipe
from models.equipe_siaps import EquipeSiaps
from models.siaps_relatorio import SiapsRelatorio
from services import cnes_publico
from services import radar_aps as radar
from services import siaps_faixas as faixas
from services import siaps_quadrimestral as sq
from services.egestor_pagamento import TIPO_POR_COMPONENTE, _parcela_rotulo
from services.siaps_catalogo import do_codigo
from services.siaps_publico import rotulo_quadrimestre

CVAT_CAMPOS = {"parametro": "parametro", "C": "cadastradas", "H": "acompanhadas", "K": "vinculadas",
               "A": "so_individual", "B": "individual_e_domiciliar", "I": "atendimentos_sujeitos_avaliacao",
               "J": "atendimentos_avaliados", "pontuacao": "nota"}


async def _cvat(db: AsyncSession, municipio_id: int) -> dict[str, dict[str, dict]]:
    """{competencia: {ine: {...}}} dos relatórios CVAT importados."""
    saida: dict[str, dict[str, dict]] = {}
    for r in (await db.execute(select(SiapsRelatorio).where(
            SiapsRelatorio.municipio_id == municipio_id, SiapsRelatorio.componente == "cvat")
            .order_by(SiapsRelatorio.competencia))).scalars():
        for linha in json.loads(r.linhas):
            saida.setdefault(r.competencia, {})[linha["ine"]] = {
                "competencia": r.competencia, "preliminar": r.dado_preliminar,
                **{nome: linha.get(k) for k, nome in CVAT_CAMPOS.items()}}
    return saida


async def _pagamento(db: AsyncSession, municipio_id: int) -> dict[str, dict[str, dict]]:
    """{parcela: {ine: situação}}. Equipe no mesmo INE em dois componentes: fica a que tiver pendência."""
    comp_cnes = {p: c for p, c in (await db.execute(select(
        EgestorPagamentoComponente.nu_parcela, EgestorPagamentoComponente.nu_comp_cnes).where(
        EgestorPagamentoComponente.municipio_id == municipio_id).distinct())).all()}
    saida: dict[str, dict[str, dict]] = {}
    for v in (await db.execute(select(EgestorValidacaoEquipe).where(
            EgestorValidacaoEquipe.municipio_id == municipio_id))).scalars():
        pend = json.loads(v.pendencias)
        por_ine = saida.setdefault(v.nu_parcela, {})
        if v.ine in por_ine and not pend:
            continue
        por_ine[v.ine] = {"parcela": v.nu_parcela, "parcela_rotulo": _parcela_rotulo(v.nu_parcela),
                          "competencia_cnes": comp_cnes.get(v.nu_parcela), "tipo": TIPO_POR_COMPONENTE.get(v.co_componente),
                          "situacao": v.st_pagamento, "ok": not pend, "cnes": v.cnes, "ine_vinculada": v.ine_vinculada,
                          "pendencias": [{"rotulo": p["rotulo"], "situacao": p["situacao"]} for p in pend]}
    return saida


def _composicao(eq: dict) -> dict:
    """Profissionais ativos por ocupação, sem identificar a pessoa."""
    grupos: dict[str, dict] = {}
    for p in eq.get("profissionais", []):
        if not p.get("ativo"):
            continue
        g = grupos.setdefault(p.get("ds_cbo") or p.get("cbo") or "Ocupação não informada",
                              {"quantidade": 0, "ch_total": 0, "entrada_mais_recente": None})
        g["quantidade"] += 1
        g["ch_total"] += p.get("ch_total") or 0
        g["entrada_mais_recente"] = max(filter(None, (g["entrada_mais_recente"], p.get("dt_entrada"))), default=None)
    return {"ativa": eq.get("ativa"), "profissionais": sum(g["quantidade"] for g in grupos.values()),
            "ocupacoes": [{"ocupacao": k, **v} for k, v in sorted(grupos.items())],
            "estabelecimentos": eq.get("estabelecimentos", [])}


async def _fontes(db: AsyncSession, municipio_id: int) -> dict:
    """Carrega tudo uma vez só."""
    regs = await sq._ativos(db, municipio_id)
    retrato = await cnes_publico.ultimo(db, municipio_id)
    return {"quad": regs, "publicados": await sq._publicados(db, municipio_id),
            "siaps": {e.ine: e for e in (await db.execute(select(EquipeSiaps).where(
                EquipeSiaps.municipio_id == municipio_id))).scalars()},
            "cvat": await _cvat(db, municipio_id), "pagamento": await _pagamento(db, municipio_id),
            "cnes": {e["ine"]: e for e in retrato.dados.get("equipes", [])} if retrato else {},
            "cnes_comp": retrato.competencia if retrato else None}


def _situacao_fontes(f: dict) -> list[dict]:
    """O que existe, até quando, e o que fazer quando falta."""
    quads = sorted({r.quadrimestre for r in f["quad"]})
    return [
        {"fonte": "SIAPS, avaliação do quadrimestre por equipe", "ate": rotulo_quadrimestre(quads[-1]) if quads else None,
         "como_obter": "Captura da área logada do SIAPS, em eGestor, Avaliação Quadrimestre."},
        {"fonte": "SIAPS, relatório CVAT mensal", "ate": _mes(max(f["cvat"])) if f["cvat"] else None,
         "como_obter": "Importar o relatório CVAT, Visão por Competência, em Relatórios SIAPS."},
        {"fonte": "CNES, composição das equipes", "ate": _mes(f["cnes_comp"]) if f["cnes_comp"] else None,
         "como_obter": "Coletar o retrato em Monitoramento CNES."},
        {"fonte": "e-Gestor, pagamento por equipe",
         "ate": _parcela_rotulo(max(f["pagamento"])) if f["pagamento"] else None,
         "como_obter": "Atualizar o Relatório de Pagamento em eGestor."}]


def _mes(comp: str) -> str:
    c = comp.replace("-", "")
    return f"{c[4:6]}/{c[:4]}"


def _nota(r) -> dict | None:
    return None if r is None else {"nota": r.nota_final, "classificacao": r.classificacao, "valida": r.equipe_valida,
                                   "homologada": r.homologada, "revisada": r.versao > 1}


def _identificacao(f: dict, ine: str) -> dict:
    """Tipo e nome: SIAPS (tipo do cofinanciamento) > captura quadrimestral > e-Gestor > CNES."""
    s, c = f["siaps"].get(ine), f["cnes"].get(ine)
    q = max((r for r in f["quad"] if r.ine == ine), key=lambda r: r.quadrimestre, default=None)
    pg = next((f["pagamento"][p][ine] for p in sorted(f["pagamento"], reverse=True) if ine in f["pagamento"][p]), None)
    est = (c or {}).get("estabelecimentos") or []
    return {"ine": ine, "nome": (s.nome if s else None) or (q.equipe if q else None) or (c or {}).get("nome") or "Sem nome",
            "tipo": (s.tipo if s else None) or (q.sg_equipe if q else None) or (pg or {}).get("tipo") or (c or {}).get("sigla"),
            "ubs": (q.ubs if q and q.ubs else None) or (est[0]["nome"] if est else None),
            "cnes": (q.cnes if q and q.cnes else None) or (est[0]["cnes"] if est else None)}


async def municipal(db: AsyncSession, municipio_id: int, ibge: str, quadrimestre: str | None = None) -> dict:
    f = await _fontes(db, municipio_id)
    comp = await radar.municipio(db, ibge)
    quads = sorted({r.quadrimestre for r in f["quad"]}, reverse=True)
    q = quadrimestre if quadrimestre in quads else (quads[0] if quads else None)
    anterior = next((x for x in quads if q and x < q), None)
    por = {(r.quadrimestre, r.componente, r.ine): r for r in f["quad"]}
    ult_cvat = f["cvat"][max(f["cvat"])] if f["cvat"] else {}
    ult_pg = f["pagamento"][max(f["pagamento"])] if f["pagamento"] else {}
    ines = ({i for i, e in f["siaps"].items() if e.ativa} | {r.ine for r in f["quad"] if r.quadrimestre == q}
            | set(ult_pg) | set(ult_cvat))
    equipes = []
    for ine in ines:
        cv, pg, cn = ult_cvat.get(ine), ult_pg.get(ine), f["cnes"].get(ine)
        equipes.append({
            **_identificacao(f, ine),
            "vinculo": _nota(por.get((q, "CVAT", ine))), "vinculo_anterior": _nota(por.get((anterior, "CVAT", ine))),
            "qualidade": _nota(por.get((q, "QUALIDADE", ine))),
            "qualidade_anterior": _nota(por.get((anterior, "QUALIDADE", ine))),
            "vinculadas": cv["vinculadas"] if cv else None, "parametro": cv["parametro"] if cv else None,
            "profissionais": _composicao(cn)["profissionais"] if cn else None,
            "pagamento": {k: pg[k] for k in ("situacao", "ok", "pendencias", "parcela_rotulo")} if pg else None})
    equipes.sort(key=lambda e: (sq.ORDEM_SG.get(e["tipo"], 9), e["nome"]))

    inds: dict[str, dict] = {}
    for r in f["quad"]:
        if r.quadrimestre != q or not r.equipe_valida:
            continue
        for i in r.indicadores or []:
            cls = i.get("classificacao")
            if cls not in faixas.ORDEM:
                continue
            d = do_codigo(i["codigo"])
            x = inds.setdefault(f"{r.sg_equipe}|{i['codigo']}", {
                "codigo": i["codigo"] if d else None, "nome": d["nome"] if d else i["codigo"], "tipo": r.sg_equipe,
                "peso": i.get("peso"), **dict.fromkeys(faixas.ORDEM, 0), "abaixo_de_bom": []})
            x[cls] += 1
            if cls in ("regular", "suficiente"):
                x["abaixo_de_bom"].append({"ine": r.ine, "equipe": r.equipe, "classificacao": cls, "resultado": i.get("score")})
    for x in inds.values():
        x["abaixo_de_bom"].sort(key=lambda e: (faixas.ORDEM.index(e["classificacao"]), e["equipe"] or ""))
    atencao = sorted((x for x in inds.values() if x["abaixo_de_bom"]),
                     key=lambda x: (-x["regular"], -x["suficiente"], x["nome"]))
    return {"quadrimestre": q, "quadrimestre_nome": rotulo_quadrimestre(q) if q else None, "quadrimestre_anterior": anterior,
            "quadrimestres": [{"id": x, "nome": rotulo_quadrimestre(x)} for x in quads],
            "preliminar": bool(q and q not in f["publicados"]),
            "comparativo": {"municipio": comp["nome"], "quadrimestre": comp["historico"][-1]["nome"], "recortes": [
                {"id": k, "nome": v[0], **comp["historico"][-1]["recortes"][k],
                 "anterior": comp["historico"][-2]["recortes"][k] if len(comp["historico"]) > 1 else None}
                for k, v in radar.RECORTES.items()]} if comp and comp["historico"] else None,
            "equipes": equipes, "indicadores_atencao": atencao, "indicadores_avaliados": len(inds),
            "cvat_competencia": _mes(max(f["cvat"])) if f["cvat"] else None, "fontes": _situacao_fontes(f)}


def _indicador(r, i: dict) -> dict:
    cod = i["codigo"]
    d = do_codigo(cod)
    return {"codigo": cod if d else None, "nome": d["nome"] if d else cod, "ficha_tecnica": d["ficha_tecnica"] if d else None,
            "nota_tecnica": d["nota_tecnica"] if d else None, "resultado": i.get("score"), "numerador": i.get("nm"),
            "denominador": i.get("dn"), "classificacao": i.get("classificacao"), "peso": i.get("peso"),
            "conceito": i.get("conceito"), "nota": i.get("nota"), "faixas": faixas.textos(cod, r.quadrimestre),
            # C7/R6 vêm por boa prática (dicionário dentro de dicionário): ficam na tela Avaliação Quadrimestre
            "mensal": [v for _k, v in sorted(i["mensal_score"].items())] if isinstance(i.get("mensal_score"), dict)
            and not any(isinstance(v, dict) for v in i["mensal_score"].values()) else None}


async def equipe(db: AsyncSession, municipio_id: int, ine: str) -> dict | None:
    f = await _fontes(db, municipio_id)
    regs = sorted((r for r in f["quad"] if r.ine == ine), key=lambda r: r.quadrimestre)
    pagamentos = [f["pagamento"][p][ine] for p in sorted(f["pagamento"], reverse=True) if ine in f["pagamento"][p]]
    cvat = [f["cvat"][c][ine] for c in sorted(f["cvat"]) if ine in f["cvat"][c]]
    cn = f["cnes"].get(ine)
    if not (regs or pagamentos or cvat or cn or ine in f["siaps"]):
        return None
    ident = _identificacao(f, ine)

    def nome(i: str | None) -> dict | None:
        return {"ine": i, "nome": _identificacao(f, i)["nome"]} if i else None
    q = regs[-1].quadrimestre if regs else None
    componentes = []
    for r in regs:
        if r.quadrimestre == q:
            componentes.append({"componente": r.componente, **_nota(r),
                                "indicadores": [_indicador(r, i) for i in r.indicadores or []]})
    ult = f["pagamento"][max(f["pagamento"])] if f["pagamento"] else {}
    return {**ident, "quadrimestre": q, "quadrimestre_nome": rotulo_quadrimestre(q) if q else None,
            "preliminar": bool(q and q not in f["publicados"]), "componentes": componentes,
            "historico": [{"quadrimestre": r.quadrimestre, "componente": r.componente, **_nota(r)} for r in regs],
            "cvat": cvat, "composicao": {**_composicao(cn), "competencia": _mes(f["cnes_comp"])} if cn else None,
            "pagamentos": pagamentos,
            "equipe_de_referencia": nome(pagamentos[0]["ine_vinculada"]) if pagamentos else None,
            "bucal_vinculadas": [nome(i) for i, v in ult.items() if v["ine_vinculada"] == ine],
            "faixas_fonte": f"Fichas técnicas do Ministério da Saúde, lidas em {'/'.join(reversed(faixas.LIDO_EM.split('-')))}",
            "fontes": _situacao_fontes(f)}
