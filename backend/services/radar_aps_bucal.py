"""
Radar APS — investigação da saúde bucal (área restrita, sempre o município da sessão).

Junta, por equipe e mês, o que as fontes oficiais já guardadas dizem:
  • SIAPS (captura da área logada): numerador, denominador, resultado e classificação mensais de B1 a B6;
  • CNES (retratos mensais): dentistas ativos, carga horária e datas de entrada e saída;
  • SISAB (relatório público de validação): registros recebidos, aprovados e reprovados por equipe.
Nada é estimado: mês sem fonte fica "sem dado". A comparação antes/depois de um treinamento descreve a mudança; não
prova a causa. LGPD: nunca devolve nome, CNS, CPF nem a chave do profissional.
"""
from __future__ import annotations

import calendar
import json

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.indicadores_aps import ResultadoMensalSiaps
from services import aps_matriz_normativa as mn
from services import cnes_publico
from services import egestor_diagnostico as dg
from services import sisab_validacao as sv
from services.siaps_captura import FONTE_CAPTURA
from services.siaps_catalogo import do_codigo

CODIGOS = ("B1", "B2", "B3", "B4", "B5", "B6")
# Quantidades mensais tiradas dos próprios numeradores e denominadores (fichas técnicas B1 a B6, maio/2026)
PRODUCAO = (("consultas", "Primeiras consultas programadas", "B1", "nm"),
            ("concluidos", "Tratamentos concluídos", "B2", "nm"),
            ("procedimentos", "Procedimentos individuais", "B5", "dn"),
            ("preventivos", "Procedimentos preventivos", "B5", "nm"),
            ("exodontias", "Exodontias", "B3", "nm"),
            ("restauracoes", "Restaurações", "B6", "dn"),
            ("tra", "Restaurações atraumáticas (TRA)", "B6", "nm"),
            ("escovacao", "Crianças em escovação supervisionada", "B4", "nm"))
MAX_MESES = 12
JANELA = 4                     # meses comparados antes e depois do treinamento
REJEICAO_RELEVANTE = 5.0       # % de registros reprovados — critério do ERSUS360, não é norma
BAIXAS = ("regular", "suficiente")


def mes_br(comp: str) -> str:
    c = comp.replace("-", "")
    return f"{c[4:6]}/{c[:4]}"


def _nt(v: float) -> str:
    s = f"{v:,.1f}".removesuffix(".0")
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def meses_br(comps: list[str]) -> str:
    return ", ".join(mes_br(c) for c in comps)


def _dentista(p: dict) -> bool:
    return str(p.get("cbo") or "").startswith(mn.CATEGORIAS["dentista"]["cbo"])


def dentista_no_mes(ine: str, comp: str, retratos: dict[str, dict[str, dict]]) -> dict:
    """situacao: sim | nao (retrato do próprio mês) · datas (sem retrato do mês, mas um vínculo conhecido cobre o mês)
    · sem_dado. Ausência nunca é deduzida das datas: quem já saiu pode não aparecer no retrato seguinte."""
    nada = {"situacao": "sem_dado", "quantidade": None, "ch": None}
    r = retratos.get(comp)
    if r is not None:
        if ine not in r:
            return nada
        ativos = [p for p in r[ine].get("profissionais", []) if p.get("ativo") and _dentista(p)]
        return {"situacao": "sim" if ativos else "nao", "quantidade": len(ativos),
                "ch": sum(p.get("ch_total") or 0 for p in ativos)}
    ini, fim = f"{comp}-01", f"{comp}-{calendar.monthrange(int(comp[:4]), int(comp[5:7]))[1]:02d}"
    for eqs in retratos.values():
        for p in (eqs.get(ine) or {}).get("profissionais", []):
            cobre = p.get("ativo") or (p.get("dt_desligamento") or "") >= ini
            if _dentista(p) and p.get("dt_entrada") and p["dt_entrada"] <= fim and cobre:
                return {**nada, "situacao": "datas"}
    return nada


def _producao(valores: dict[str, dict]) -> dict[str, float | None]:
    return {k: valores.get(cod, {}).get(campo) for k, _r, cod, campo in PRODUCAO}


def sem_producao(producao: dict) -> bool:
    """Todas as quantidades publicadas e iguais a zero."""
    return all(v == 0 for v in producao.values())


def _causa(id_: str, nome: str, situacao: str, confianca: str | None, evidencia: str) -> dict:
    return {"id": id_, "nome": nome, "situacao": situacao, "confianca": confianca, "evidencia": evidencia}


def _recursos_humanos(meses: list[dict], c) -> dict:
    sem = [m for m in meses if m["dentista"]["situacao"] == "nao"]
    desconhecidos = [m for m in meses if m["dentista"]["situacao"] == "sem_dado"]
    parados = [m for m in sem if m["sem_producao"]]
    if parados:
        r = ("contribui", "alta", f"Sem cirurgião-dentista no CNES e sem produção em {c(parados)}.")
    elif sem:
        r = ("verificar", "media", f"O CNES não mostra dentista em {c(sem)}, mas o SIAPS tem produção da equipe. "
                                   "Pode ser cadastro atrasado ou saída no meio do mês.")
    elif desconhecidos:
        r = ("sem_dado", None, f"Não há retrato do CNES nem vínculo conhecido de dentista que cubra {c(desconhecidos)}. "
                               "Confira a escala e as datas no cadastro municipal.")
    else:
        r = ("nao_explica", "media", "Havia dentista vinculado em todos os meses. O CNES não mostra férias, licença nem falta.")
    return _causa("rh", "Recursos humanos", *r)


def _registro(meses: list[dict], c) -> dict:
    cons = [m for m in meses if m["sisab"]]
    rejeit = [m for m in cons if (m["sisab"]["pct_reprovados"] or 0) >= REJEICAO_RELEVANTE]
    parados = [m for m in meses if m["sem_producao"] and m["dentista"]["situacao"] in ("sim", "datas")]
    if rejeit:
        r = ("contribui", "media", "O SISAB reprovou " + "; ".join(
            f"{_nt(m['sisab']['pct_reprovados'])}% dos registros em {mes_br(m['competencia'])} "
            f"(motivos: {', '.join(m['sisab']['motivos']) or 'não informados'})" for m in rejeit) + ".")
    elif parados:
        nada = [m for m in parados if m["sisab"] and m["sisab"]["recebidos"] == 0]
        r = ("contribui" if nada else "verificar", "alta" if nada else "media",
             f"Havia dentista vinculado e nenhuma produção em {c(parados)}. "
             + (f"O SISAB não recebeu registro da equipe em {c(nada)}. " if nada else "")
             + "Confira no PEC se houve atendimento sem registro, registro sem a equipe ou falha no envio.")
    elif cons and len(cons) == len(meses):
        r = ("nao_explica", "media", f"O SISAB reprovou menos de {_nt(REJEICAO_RELEVANTE)}% dos registros em {c(cons)}. "
                                     "Atendimento que não foi registrado não aparece em nenhuma fonte.")
    else:
        r = ("sem_dado", None, f"Falta consultar a validação do SISAB em {c([m for m in meses if not m['sisab']])}.")
    return _causa("registro", "Registro e envio", *r)


def _assistencia(meses: list[dict]) -> dict:
    """Só se avalia onde houve produção."""
    ativos = [m for m in meses if not m["sem_producao"]]
    nomes = lambda cods: ", ".join(do_codigo(x)["nome"] for x in cods)  # noqa: E731
    if not ativos:
        return _causa("assistencia", "Assistência", "sem_dado", None, "Sem produção no período, não dá para avaliar o atendimento.")
    baixos = []
    for cod in CODIGOS:
        n = sum(m["indicadores"].get(cod, {}).get("classificacao") in BAIXAS for m in ativos)
        if n and n * 2 >= len(ativos):
            baixos.append(cod)
    if not baixos:
        return _causa("assistencia", "Assistência", "nao_explica", "media",
                      "Com a equipe produzindo, os indicadores ficaram em Bom ou Ótimo na maioria dos meses.")
    zero = [cod for cod in baixos if all(m["indicadores"].get(cod, {}).get("nm") == 0 for m in ativos)]
    return _causa("assistencia", "Assistência", "verificar" if baixos == zero else "contribui", "baixa" if baixos == zero else "media",
                  f"Com a equipe produzindo, ficaram abaixo de Bom em metade dos meses ou mais: {nomes(baixos)}."
                  + (f" Zerado em todos os meses: {nomes(zero)}. Isso pode ser ação não feita ou não registrada." if zero else ""))


def naturezas(meses: list[dict]) -> list[dict]:
    """Separa recursos humanos, registro e assistência. Mesma escala do vínculo: contribui | nao_explica | verificar | sem_dado."""
    c = lambda ms: meses_br([m["competencia"] for m in ms])  # noqa: E731
    return [_recursos_humanos(meses, c), _registro(meses, c), _assistencia(meses)]


def _media(vs: list[float | None]) -> float | None:
    x = [v for v in vs if v is not None]
    return round(sum(x) / len(x), 2) if x else None


def _somar(linhas: list[dict[str, dict]]) -> dict[str, dict]:
    """Soma numeradores e denominadores das equipes no mês e refaz o percentual (não é resultado oficial do SIAPS)."""
    saida = {}
    for cod in CODIGOS:
        vs = [l[cod] for l in linhas if cod in l and l[cod]["nm"] is not None and l[cod]["dn"] is not None]
        if vs:
            nm, dn = sum(v["nm"] for v in vs), sum(v["dn"] for v in vs)
            saida[cod] = {"nm": nm, "dn": dn, "resultado": round(100 * nm / dn, 2) if dn else None}
    return saida


def comparar(serie: list[tuple[str, dict[str, dict]]], treinamento: str) -> dict:
    """Médias mensais antes e depois. O mês do treinamento fica fora dos dois lados."""
    antes = [x for x in serie if x[0] < treinamento][-JANELA:]
    depois = [x for x in serie if x[0] > treinamento][:JANELA]

    def prod(lado, k):
        return _media([_producao(v)[k] for _c, v in lado])

    def res(lado, cod):
        return _media([v.get(cod, {}).get("resultado") for _c, v in lado])
    return {"antes": [c for c, _ in antes], "depois": [c for c, _ in depois],
            "producao": [{"id": k, "nome": r, "antes": prod(antes, k), "depois": prod(depois, k)} for k, r, _c, _f in PRODUCAO],
            "indicadores": [{"codigo": c, "nome": do_codigo(c)["nome"], "antes": res(antes, c), "depois": res(depois, c)}
                            for c in CODIGOS]}


async def sisab_consultado(db: AsyncSession, municipio_id: int) -> dict[str, dict]:
    """{competencia: resposta oficial do SISAB} das consultas já feitas com sucesso."""
    return {comp: json.loads(ev.payload or "{}") for (fonte, comp), ev in (await dg.evidencias(db, municipio_id)).items()
            if fonte == dg.FONTE_SISAB and ev.situacao == "ok"}


def resumo_sisab(payload: dict | None, ine: str) -> dict | None:
    if payload is None:
        return None
    r = sv.resumo_ine(payload, ine)
    return {"recebidos": r["recebidos"], "aprovados": r["aprovados"], "reprovados": r["reprovados"],
            "motivos": sorted(r["reprovados_por_motivo"]), "preliminar": r["preliminar"],
            "pct_reprovados": round(100 * r["reprovados"] / r["recebidos"], 1) if r["recebidos"] else None}


async def _mensal(db: AsyncSession, ibge: str) -> tuple[dict[str, dict[str, dict[str, dict]]], dict[str, str]]:
    """{ine: {competencia: {codigo: {...}}}} e o nome mais recente de cada equipe."""
    saida: dict = {}
    nomes: dict[str, str] = {}
    for r in (await db.execute(select(ResultadoMensalSiaps).where(
            ResultadoMensalSiaps.municipio_ibge == ibge, ResultadoMensalSiaps.fonte == FONTE_CAPTURA,
            ResultadoMensalSiaps.indicador_codigo.in_(CODIGOS)).order_by(ResultadoMensalSiaps.competencia))).scalars():
        nomes[r.equipe_ine] = r.equipe_nome or r.equipe_ine
        saida.setdefault(r.equipe_ine, {}).setdefault(r.competencia, {})[r.indicador_codigo] = {
            "nm": r.numerador, "dn": r.denominador, "resultado": r.resultado_pct, "classificacao": r.classificacao}
    return saida, nomes


def _cnes_atual(eq: dict | None, comp: str) -> dict | None:
    if not eq:
        return None
    dent = [p for p in eq.get("profissionais", []) if p.get("ativo") and _dentista(p)]
    return {"competencia": mes_br(comp), "ativa": eq.get("ativa"), "dentistas": len(dent),
            "ch": sum(p.get("ch_total") or 0 for p in dent),
            "entrada": max((p["dt_entrada"] for p in dent if p.get("dt_entrada")), default=None),
            "referencia": [v["nome"] for v in eq.get("equipes_vinculadas") or []]}


async def painel(db: AsyncSession, municipio_id: int, ibge: str, treinamento: str | None = None) -> dict:
    dados, nomes = await _mensal(db, ibge)
    comps = sorted({c for m in dados.values() for c in m})[-MAX_MESES:]
    if not comps:
        return {"situacao_dado": "sem_captura", "competencias": [], "equipes": []}
    retratos = {f"{r.competencia[:4]}-{r.competencia[4:6]}": {e["ine"]: e for e in r.dados.get("equipes", [])}
                for r in await cnes_publico.historico(db, municipio_id)}
    sisab = await sisab_consultado(db, municipio_id)
    quad = lambda c: (c[:4], (int(c[5:7]) - 1) // 4)  # noqa: E731
    recentes = [c for c in comps if quad(c) == quad(comps[-1])]
    ult = max(retratos, default=None)
    equipes = []
    for ine, por_mes in dados.items():
        meses = []
        for c in comps:
            if c in por_mes:
                prod = _producao(por_mes[c])
                meses.append({"competencia": c, "indicadores": por_mes[c], "producao": prod, "sem_producao": sem_producao(prod),
                              "dentista": dentista_no_mes(ine, c, retratos), "sisab": resumo_sisab(sisab.get(c), ine)})
        if not meses:
            continue
        janela = [m for m in meses if m["competencia"] in recentes]
        equipes.append({
            "ine": ine, "nome": nomes[ine], "meses": meses, "naturezas": naturezas(janela) if janela else [],
            "cnes": _cnes_atual(retratos[ult].get(ine), ult) if ult else None,
            "continuidade": {"iniciados": sum(m["producao"]["consultas"] or 0 for m in meses),
                             "concluidos": sum(m["producao"]["concluidos"] or 0 for m in meses), "meses": len(meses),
                             "parados": [m["competencia"] for m in meses if m["sem_producao"]],
                             "ausentes": [c for c in comps if c not in por_mes]},
            "comparacao": comparar([(m["competencia"], m["indicadores"]) for m in meses], treinamento) if treinamento else None})
    equipes.sort(key=lambda e: e["nome"])

    inds = []
    for cod in CODIGOS:
        d, abaixo = do_codigo(cod), []
        for e in equipes:
            vs = [m["indicadores"][cod] for m in e["meses"] if m["competencia"] in recentes and cod in m["indicadores"]]
            n = sum(v["classificacao"] in BAIXAS for v in vs)
            if n:
                abaixo.append({"ine": e["ine"], "equipe": e["nome"], "meses_abaixo": n, "meses": len(vs),
                               "media": _media([v["resultado"] for v in vs])})
        abaixo.sort(key=lambda x: (-x["meses_abaixo"], x["equipe"]))
        inds.append({"codigo": cod, "nome": d["nome"], "ficha_tecnica": d["ficha_tecnica"], "comprometem": abaixo})
    municipio = [(c, _somar([m["indicadores"] for e in equipes for m in e["meses"] if m["competencia"] == c])) for c in comps]
    return {"situacao_dado": "oficial", "competencias": comps, "periodo_recente": recentes,
            "producao_rotulos": [{"id": k, "nome": r} for k, r, _c, _f in PRODUCAO], "indicadores": inds, "equipes": equipes,
            "municipio": [{"competencia": c, "producao": _producao(v)} for c, v in municipio],
            "treinamento": treinamento, "comparacao": comparar(municipio, treinamento) if treinamento else None,
            "retratos": [c for c in comps if c in retratos], "sisab": [c for c in comps if c in sisab],
            "limites": ["Nenhuma fonte consultada mostra o código de cada procedimento registrado. Erro de código só se confere no PEC.",
                        "O CNES não mostra férias, licença ou falta do dentista.",
                        "Os resultados mensais são preliminares. O SIAPS pode revisá-los até fechar o quadrimestre."]}
