"""
Radar APS — auditoria automatizada (área restrita, sempre o município da sessão).

Roda regras sobre os dados oficiais já guardados e devolve alertas com evidência, fonte, hipótese, confiança, ação e
responsável sugerido. Alerta é ponto de investigação, não irregularidade. Cada regra também diz se foi testada: "nada
encontrado" e "sem dado para testar" são coisas diferentes. Nada é gravado e nenhum dado de pessoa é devolvido.
"""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.egestor_ausencia import EgestorAusencia, EgestorAusenciaColeta
from models.equipe_siaps import EquipeSiaps
from models.indicadores_aps import ResultadoMensalSiaps
from services import aps_parametros as ap
from services import cnes_validacao
from services import radar_aps_bucal as bucal
from services import radar_aps_painel as interno
from services import radar_aps_vinculo as vinculo
from services.siaps_captura import FONTE_CAPTURA
from services.siaps_catalogo import do_codigo

# Critérios do ERSUS360 para chamar atenção (não são norma do Ministério)
QUEDA_PCT, QUEDA_BASE_MIN, QUEDA_MESES = 50, 30, 3
PERTO_VINCULO_PCT, PERTO_QUALIDADE = 10, 0.5

APS, CNES, BUCAL, PEC, FIN = ("Coordenação da Atenção Primária", "Responsável pelo CNES", "Coordenação de Saúde Bucal",
                              "Responsável pelo PEC e envio da produção", "Gestão do Fundo Municipal de Saúde")
REGRAS = {"financiamento": "Risco de redução do financiamento", "sem_profissional": "Equipe sem profissional obrigatório",
          "sem_producao": "Equipe sem produção", "queda": "Queda abrupta de produção", "rejeitados": "Registros rejeitados",
          "divergencia": "Divergência entre CNES, SIAPS e e-Gestor", "menos_de_mil": "Menos de 1.000 pessoas vinculadas",
          "abaixo_parametro": "População abaixo do parâmetro", "indicador_baixo": "Indicadores com baixo desempenho",
          "inconsistencia": "Numerador e denominador inconsistentes", "perto": "Perto da classificação seguinte",
          "cadastro": "Cadastros desatualizados", "pec": "Divergência com o PEC"}
PRIORIDADES = ("alta", "media", "baixa")
# produção acompanhada em cada tipo de equipe: código do indicador → (campo, o que é)
_DEMANDA = ("denominador", "atendimentos por demanda programada e espontânea")
VOLUME = {"C1": _DEMANDA, "R1": _DEMANDA, "B5": ("denominador", "procedimentos odontológicos individuais"),
          "M1": ("numerador", "atendimentos da eMulti")}
RAZAO_100 = ("C1", "R1", "B1", "B3", "B4", "B5", "B6", "M2")   # o numerador faz parte do denominador
_nt, _mes = vinculo._nt, bucal.mes_br


class _Lista:
    def __init__(self) -> None:
        self.alertas: list[dict] = []
        self.sem_dado: dict[str, str] = {}

    def add(self, regra: str, prioridade: str, eq: dict, evidencia: str, fonte: str, hipotese: str, confianca: str,
            acao: str, responsavel: str) -> None:
        self.alertas.append({"regra": regra, "titulo": REGRAS[regra], "prioridade": prioridade,
                             "ine": eq.get("ine"), "equipe": eq.get("nome") or "Equipe sem nome", "tipo": eq.get("tipo"),
                             "evidencia": evidencia, "fonte": fonte, "hipotese": hipotese, "confianca": confianca,
                             "acao": acao, "responsavel": responsavel})


def _vinculo(a: _Lista, v: dict) -> None:
    if v["situacao_dado"] != "oficial":
        for r in ("menos_de_mil", "abaixo_parametro"):
            a.sem_dado[r] = "Falta importar o relatório CVAT do SIAPS."
        return
    fonte = f"SIAPS, relatório CVAT de {_mes(v['competencia'])}"
    for e in v["equipes"]:
        m, K = e.get("calculo"), e.get("vinculadas")
        if not m or K is None:
            continue
        P, prox = m["parametro"], e["proxima"]
        if K < 1000:
            a.add("menos_de_mil", "media", e, f"{_nt(K)} pessoas vinculadas.", fonte,
                  "Território pequeno, pessoas cadastradas em outra equipe ou cadastro por fazer. Não é irregularidade.", "baixa",
                  "Conferir o território e os cadastros da equipe antes de qualquer conclusão.", APS)
        if K < P:
            a.add("abaixo_parametro", "media" if m["classificacao"] in bucal.BAIXAS else "baixa", e,
                  f"{_nt(K)} pessoas vinculadas para um parâmetro de {_nt(P)} ({_nt(round(100 * K / P, 1))}%).",
                  fonte, "Poucas pessoas cadastradas para o parâmetro da equipe.", "alta",
                  f"Cadastrar ao menos {_nt(prox['cadastrar'])} pessoas para chegar a {ap.ROTULO_CLASSE[prox['alvo']]}."
                  if prox and prox["cadastrar"] else "Manter os cadastros atualizados.", APS)
        if prox and max(prox["cadastrar"], prox["acompanhar"]) * 100 <= PERTO_VINCULO_PCT * P:
            a.add("perto", "media", e,
                  f"Vínculo com nota {_nt(m['nota'])}. Para chegar a {ap.ROTULO_CLASSE[prox['alvo']]} faltam {_nt(prox['cadastrar'])} "
                  f"pessoas com cadastro completo e {_nt(prox['acompanhar'])} acompanhadas.", f"{fonte}, com cálculo do ERSUS360",
                  "Esforço pequeno para mudar de classificação.", "media", "Priorizar cadastro e acompanhamento nesta equipe.", APS)
        cad, aco = m["cadastradas"], m["acompanhadas"]
        erros = []
        if e["confere"] is False:
            erros.append(f"a nota publicada é {_nt(e['nota_siaps'])} e o cálculo dá {_nt(m['nota'])}")
        if K > cad:
            erros.append(f"há {_nt(K)} vinculadas para {_nt(cad)} cadastradas")
        if aco > cad:
            erros.append(f"há {_nt(aco)} acompanhadas para {_nt(cad)} cadastradas")
        if erros:
            a.add("inconsistencia", "media", e, f"No vínculo, {'; '.join(erros)}.", fonte, "Relatório em reprocessamento ou erro na fonte.",
                  "media", "Baixar de novo o relatório. Se continuar, perguntar ao Ministério da Saúde.", APS)


def _cnes(a: _Lista, val: dict | None, siaps: dict[str, EquipeSiaps]) -> None:
    if val is None:
        for r in ("sem_profissional", "divergencia"):
            a.sem_dado[r] = "Falta coletar o retrato do CNES em Monitoramento CNES."
        return
    fonte = f"CNES, competência {_mes(val['competencia_cnes'])}"
    ativas = [e for e in val["equipes"] if e["ativa"]]
    no_cnes = {e["ine"] for e in ativas}
    for e in ativas:
        for c in e["criterios"]:     # só composição: os outros critérios citam nomes de profissionais
            if c["criterio"].startswith("Composição") and c["situacao"] == cnes_validacao.IRREGULAR:
                a.add("sem_profissional", "alta", e, f"{c['diferenca']}. Exigência: {c['exigencia']}.", fonte,
                      "Vaga aberta ou cadastro não atualizado no CNES.", "alta",
                      "Confirmar se a vaga está aberta. Se há profissional, incluir no CNES. Se não há, repor.",
                      BUCAL if e["tipo"] == "eSB" else CNES)
        if siaps and e["ine"] not in siaps and e["tipo"] in ("eSF", "eAP", "eSFR", "eSB", "eMulti"):
            a.add("divergencia", "baixa", e, "Ativa no CNES e fora da lista de equipes do SIAPS.", f"{fonte}, e lista de equipes do SIAPS",
                  "Equipe nova, sem homologação ou custeada só pelo município.", "baixa",
                  "Conferir credenciamento e homologação no e-Gestor.", APS)
    for s in siaps.values():
        if s.ine not in no_cnes:
            a.add("divergencia", "alta", {"ine": s.ine, "nome": s.nome, "tipo": s.tipo},
                  "Ativa no SIAPS e sem cadastro ativo no CNES.", f"{fonte}, e lista de equipes do SIAPS",
                  "Equipe desativada, INE trocado ou retrato do CNES incompleto.", "media", "Conferir o INE no CNES.", CNES)
    for ine in val["egestor_sem_cnes"]:
        if ine not in siaps:
            a.add("divergencia", "alta", {"ine": ine, "nome": f"INE {ine}"},
                  "Aparece no pagamento do e-Gestor e não está ativa no CNES.", f"{fonte}, e e-Gestor",
                  "Equipe desativada ou INE trocado.", "media", "Conferir o INE no CNES.", CNES)


async def _ausencia(a: _Lista, db: AsyncSession, municipio_id: int, identificar) -> set[str] | None:
    """Equipes sem produção na última competência consultada no e-Gestor. None = nunca consultado."""
    comp = (await db.execute(select(func.max(EgestorAusenciaColeta.competencia)).where(
        EgestorAusenciaColeta.municipio_id == municipio_id))).scalar()
    if not comp:
        return None
    vistos = set()
    for r in (await db.execute(select(EgestorAusencia).where(
            EgestorAusencia.municipio_id == municipio_id, EgestorAusencia.competencia == comp,
            EgestorAusencia.tipo_registro == "equipe"))).scalars():
        vistos.add(r.ine)
        n = r.qt_consecutivas or 1
        a.add("sem_producao", "alta", identificar(r.ine), f"Ausência de produção válida em {_mes(comp)}, "
              + ("no 1º mês." if n == 1 else f"no {n}º mês seguido{' ou mais' if n > 3 else ''}."),
              "e-Gestor, relatório público de ausência de envio",
              "Equipe sem atendimento, registro sem a equipe ou falha no envio.", "alta",
              "Conferir no PEC o registro e o envio do mês. O diagnóstico está em eGestor, Ausência de envio.", PEC)
    return vistos


def _bucal(a: _Lista, b: dict, ja_vistos: set[str]) -> None:
    if b["situacao_dado"] != "oficial":
        return
    ult = b["competencias"][-1]
    for e in b["equipes"]:
        eq, m = {"ine": e["ine"], "nome": e["nome"], "tipo": "eSB"}, e["meses"][-1]
        if m["competencia"] == ult and m["sem_producao"] and e["ine"] not in ja_vistos:
            rh = m["dentista"]["situacao"] == "nao"
            a.add("sem_producao", "alta", eq, f"Os seis indicadores de saúde bucal estão sem produção em {_mes(ult)}."
                  + (" O CNES do mês não mostra dentista na equipe." if rh else ""), "SIAPS, resultado mensal" + (", e CNES" if rh else ""),
                  "Falta de dentista." if rh else "Ausência do profissional, atendimento sem registro ou falha no envio.",
                  "alta" if rh else "media", "Confirmar a vaga. Repor o dentista ou corrigir o CNES." if rh else "Conferir a escala do dentista e os registros no PEC.", BUCAL)
        sem = [x["competencia"] for x in e["meses"] if x["dentista"]["situacao"] == "nao" and not x["sem_producao"]]
        if sem:
            a.add("divergencia", "media", eq, f"Há produção odontológica em {bucal.meses_br(sem)} sem dentista na equipe pelo CNES.",
                  "SIAPS, resultado mensal, e CNES", "Cadastro do dentista atrasado ou registro feito na equipe errada.", "media",
                  "Conferir no CNES a lotação do dentista que registrou os atendimentos.", CNES)


def _razoes(r: ResultadoMensalSiaps) -> str | None:
    """Texto da inconsistência entre numerador, denominador e resultado; None se estiver coerente."""
    nm, dn, res = r.numerador, r.denominador, r.resultado_pct
    if nm is None or dn is None:
        return None
    nome = (do_codigo(r.indicador_codigo) or {}).get("nome", r.indicador_codigo)
    if dn == 0:
        return f"{nome} tem numerador {_nt(nm)} e denominador zero" if nm > 0 else None
    if r.indicador_codigo not in RAZAO_100:
        return None
    if nm > dn:
        return f"{nome} tem numerador {_nt(nm)} maior que o denominador {_nt(dn)}"
    if res is not None and abs(100 * nm / dn - res) > 0.05:
        return f"{nome} foi publicado com {_nt(res)}%, mas {_nt(nm)} ÷ {_nt(dn)} dá {_nt(100 * nm / dn)}%"
    return None


async def _mensal(a: _Lista, db: AsyncSession, ibge: str, identificar) -> None:
    regs = (await db.execute(select(ResultadoMensalSiaps).where(
        ResultadoMensalSiaps.municipio_ibge == ibge, ResultadoMensalSiaps.fonte == FONTE_CAPTURA)
        .order_by(ResultadoMensalSiaps.competencia))).scalars().all()
    if not regs:
        a.sem_dado["queda"] = "Falta a captura mensal do SIAPS."
        a.sem_dado["inconsistencia"] = "Falta a captura mensal do SIAPS. Só o relatório de vínculo pode ser testado."
        return
    ult = regs[-1].competencia
    series: dict[tuple[str, str], list] = {}
    erros: dict[str, list[str]] = {}
    for r in regs:
        if r.indicador_codigo in VOLUME:
            series.setdefault((r.equipe_ine, r.indicador_codigo), []).append(
                (r.competencia, getattr(r, VOLUME[r.indicador_codigo][0])))
        if r.competencia == ult and (texto := _razoes(r)):
            erros.setdefault(r.equipe_ine, []).append(texto)
    for ine, textos in erros.items():
        a.add("inconsistencia", "media", identificar(ine), "; ".join(textos) + ".", f"SIAPS, resultado mensal de {_mes(ult)}",
              "Dado em reprocessamento ou erro na fonte.", "media",
              "Capturar de novo o SIAPS. Se continuar, perguntar ao Ministério da Saúde.", APS)
    testadas = 0
    for (ine, cod), s in series.items():
        s = s[-QUEDA_MESES - 1:]
        if len(s) <= QUEDA_MESES or s[-1][0] != ult or any(v is None for _c, v in s):
            continue
        testadas += 1
        base, agora = sum(v for _c, v in s[:-1]) / QUEDA_MESES, s[-1][1]
        if base >= QUEDA_BASE_MIN and agora <= base * (1 - QUEDA_PCT / 100):
            a.add("queda", "media", identificar(ine), f"{_nt(agora)} {VOLUME[cod][1]} em {_mes(ult)}, contra média de {_nt(round(base))} nos "
                  f"{QUEDA_MESES} meses anteriores (queda de {_nt(round(100 - 100 * agora / base))}%).", "SIAPS, resultado mensal",
                  "Férias, falta de profissional, registro atrasado ou mês ainda em processamento.", "media",
                  "Conferir a escala do mês e o envio da produção no PEC.", BUCAL if cod == "B5" else APS)
    if not testadas:
        a.sem_dado["queda"] = f"São precisos {QUEDA_MESES + 1} meses capturados do SIAPS."


def _sisab(a: _Lista, sisab: dict[str, dict], identificar) -> None:
    if not sisab:
        a.sem_dado["rejeitados"] = "Falta consultar a validação do SISAB. A consulta é feita na aba Saúde bucal."
        return
    comp = max(sisab)
    for ine in sorted({l["ine"] for l in sisab[comp].get("total", []) if l.get("ine")}):
        r = bucal.resumo_sisab(sisab[comp], ine)
        if (r["pct_reprovados"] or 0) >= bucal.REJEICAO_RELEVANTE:
            a.add("rejeitados", "alta" if r["pct_reprovados"] >= 20 else "media", identificar(ine),
                  f"{_nt(r['reprovados'])} de {_nt(r['recebidos'])} registros reprovados em {_mes(comp)} ({_nt(r['pct_reprovados'])}%). "
                  f"Motivos: {', '.join(r['motivos'])}.", "SISAB, relatório público de validação" + (" (preliminar)" if r["preliminar"] else ""),
                  "Profissional, ocupação, equipe ou unidade diferente do CNES.", "alta",
                  "Corrigir o cadastro no CNES e no PEC e reenviar dentro do prazo.", PEC)


def _quadrimestre(a: _Lista, p: dict, regs: list) -> None:
    q = p["quadrimestre"]
    if not q:
        a.sem_dado["indicador_baixo"] = "Falta a avaliação do quadrimestre no SIAPS."
        return
    fonte = f"SIAPS, {p['quadrimestre_nome']}" + (" (preliminar)" if p["preliminar"] else "")
    por: dict[str, dict] = {}
    for i in p["indicadores_atencao"]:
        if i["codigo"] is None:          # dimensões do vínculo têm regra própria
            continue
        for e in i["abaixo_de_bom"]:
            x = por.setdefault(e["ine"], {"ine": e["ine"], "nome": e["equipe"], "tipo": i["tipo"], "regular": [], "suficiente": []})
            x[e["classificacao"]].append(i["nome"])
    for x in por.values():
        if x["regular"]:
            a.add("indicador_baixo", "media", x, "Regular em: " + ", ".join(x["regular"]) + "."
                  + (" Suficiente em: " + ", ".join(x["suficiente"]) + "." if x["suficiente"] else ""), fonte,
                  "Boas práticas não realizadas ou não registradas.", "media",
                  "Abrir a ficha da equipe, ver a meta de cada indicador e organizar a busca ativa.", BUCAL if x["tipo"] == "eSB" else APS)
    # cortes do Componente Qualidade (NT 8/2026 e NT 12/2026, Quadro 6): Bom inclui o 5; os outros exigem passar do corte
    alvos = {"regular": ("Suficiente começa acima de", 2.5), "suficiente": ("Bom começa em", 5), "bom": ("Ótimo começa acima de", 7.5)}
    for r in regs:
        if r.quadrimestre != q or r.componente != "QUALIDADE" or r.nota_final is None or r.classificacao not in alvos:
            continue
        texto, corte = alvos[r.classificacao]
        if 0 <= corte - r.nota_final <= PERTO_QUALIDADE:
            a.add("perto", "media", {"ine": r.ine, "nome": r.equipe, "tipo": r.sg_equipe},
                  f"Qualidade com nota {_nt(r.nota_final)}. {texto} {_nt(corte)}.", fonte,
                  "Um indicador que suba de faixa pode mudar a classificação.", "alta",
                  "Escolher na ficha da equipe o indicador de maior peso mais perto da faixa seguinte.",
                  BUCAL if r.sg_equipe == "eSB" else APS)


def _financiamento(a: _Lista, pagamento: dict, val: dict | None, identificar) -> None:
    if pagamento:
        for ine, pg in pagamento[max(pagamento)].items():
            if not pg["ok"]:
                a.add("financiamento", "alta", identificar(ine), "; ".join(f"{x['rotulo']}: {x['situacao']}" for x in pg["pendencias"]) + ".",
                      f"e-Gestor, {pg['parcela_rotulo']}", "Pendência que pode suspender ou reduzir o pagamento da equipe.", "alta",
                      "Regularizar a pendência e conferir a parcela seguinte.", FIN)
    else:
        a.sem_dado["financiamento"] = "Falta atualizar o Relatório de Pagamento em eGestor."
    for e in (val or {}).get("equipes", []):
        for c in e["criterios"]:
            if e["ativa"] and c["criterio"].startswith("Risco de suspensão"):
                a.add("financiamento", "alta" if c["situacao"] == cnes_validacao.IRREGULAR else "media", e,
                      f"{c['exigencia']}. {c['situacao_cnes']}.", f"CNES, competência {_mes(val['competencia_cnes'])}",
                      "Ausência na equipe mínima.", "alta", "Repor o profissional ou corrigir o CNES antes do fechamento da competência.", CNES)


async def painel(db: AsyncSession, municipio_id: int, ibge: str) -> dict:
    f = await interno._fontes(db, municipio_id)
    val = await cnes_validacao.montar(db, municipio_id)
    tipos = {e["ine"]: e["tipo"] for e in (val or {}).get("equipes", [])}

    def identificar(ine: str) -> dict:
        i = interno._identificacao(f, ine)
        return {"ine": ine, "nome": i["nome"] if i["nome"] != "Sem nome" else f"INE {ine}", "tipo": i["tipo"] or tipos.get(ine)}

    a = _Lista()
    _financiamento(a, f["pagamento"], val, identificar)
    _cnes(a, val, {i: e for i, e in f["siaps"].items() if e.ativa})
    _vinculo(a, await vinculo.painel(db, municipio_id, ibge))
    _quadrimestre(a, await interno.municipal(db, municipio_id, ibge), f["quad"])
    b = await bucal.painel(db, municipio_id, ibge)
    vistos = await _ausencia(a, db, municipio_id, identificar)
    _bucal(a, b, vistos or set())
    await _mensal(a, db, ibge, identificar)
    _sisab(a, await bucal.sisab_consultado(db, municipio_id), identificar)
    falta_vinculo, falta_qualidade = "menos_de_mil" in a.sem_dado, "indicador_baixo" in a.sem_dado
    if falta_vinculo or falta_qualidade:
        a.sem_dado["perto"] = " ".join(a.sem_dado[r] for r, falta in (("menos_de_mil", falta_vinculo), ("indicador_baixo", falta_qualidade)) if falta)
    if vistos is None:
        a.sem_dado["sem_producao"] = ("Falta consultar a ausência de envio no e-Gestor."
                                      + (" Só a saúde bucal foi testada, pelo SIAPS." if b["situacao_dado"] == "oficial" else ""))
    a.sem_dado["cadastro"] = "O SIAPS não informa a data da última atualização do cadastro. Depende da leitura autorizada do PEC."
    a.sem_dado["pec"] = "Depende da leitura autorizada do PEC municipal."
    ordem = list(REGRAS)
    a.alertas.sort(key=lambda x: (PRIORIDADES.index(x["prioridade"]), ordem.index(x["regra"]), x["equipe"]))
    return {"alertas": [{"id": i, **x} for i, x in enumerate(a.alertas, 1)],
            "por_prioridade": {n: sum(x["prioridade"] == n for x in a.alertas) for n in PRIORIDADES},
            "regras": [{"id": r, "nome": n, "encontrados": sum(x["regra"] == r for x in a.alertas), "sem_dado": a.sem_dado.get(r)}
                       for r, n in REGRAS.items()],
            "criterios": [f"Queda abrupta: o mês ficou {QUEDA_PCT}% ou mais abaixo da média dos {QUEDA_MESES} anteriores.",
                          f"Registros rejeitados: {_nt(bucal.REJEICAO_RELEVANTE)}% ou mais reprovados no mês.",
                          f"Perto da classificação: faltam pessoas equivalentes a até {PERTO_VINCULO_PCT}% do parâmetro, ou até "
                          f"{_nt(PERTO_QUALIDADE)} ponto na nota de qualidade."]}
