"""
Documentos da proposta elaborada (Word e PDF). Nada é calculado aqui: usa os campos, metas, plano e a validação
gravados na elaboração. O que falta sai como [INFORMAR: …] ou linha em branco — nunca preenchido por suposição.
Enquanto não houver aprovação humana, todo documento sai marcado como MINUTA.
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field
from datetime import date, datetime
from xml.sax.saxutils import escape

from models.investsus import PropostaInvestSUS
from models.proposta_ia import PropostaIA
from services import investsus_federal as fed
from services import propostas_acoes as A
from services import propostas_ia as ag
from services import propostas_normas as P

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro",
         "dezembro"]

TIPOS: dict[str, str] = {
    "proposta_tecnica": "Proposta técnica",
    "plano_trabalho": "Plano de ação / plano de trabalho",
    "plano_aplicacao": "Plano de aplicação financeira",
    "justificativa": "Justificativa técnica",
    "oficio_cib": "Ofício de encaminhamento à CIR/CIB",
    "oficio_parlamentar": "Ofício de solicitação de recurso parlamentar",
    "minuta_resolucao": "Minuta de resolução (Conselho Municipal de Saúde)",
    "declaracoes": "Declarações do programa",
    "resposta_diligencia": "Resposta à diligência",
    "relatorio_acompanhamento": "Relatório de acompanhamento",
    "relatorio_execucao": "Relatório de execução física e financeira",
}
MIME = {"pdf": "application/pdf",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


@dataclass
class Secao:
    titulo: str | None
    paragrafos: list[str] = field(default_factory=list)
    tabela: tuple[list[str], list[list]] | None = None
    centro: bool = False


def disponiveis(p: PropostaInvestSUS, el: PropostaIA) -> list[dict]:
    mod = ag.modalidade_de(p)
    r = P.regra(el.regra)
    motivos = {
        "oficio_parlamentar": None if mod in ("rp6", "rp7", "rp8") else "Proposta de programa não tem autor parlamentar.",
        "oficio_cib": None if r.get("cib") else "A norma desta proposta não exige CIR/CIB.",
        "declaracoes": None if r["requisitos"] else "A norma conferida não lista declarações próprias.",
        "resposta_diligencia": None if el.diligencias else "Nenhuma diligência analisada.",
    }
    return [{"codigo": k, "nome": v, "disponivel": motivos.get(k) is None, "motivo": motivos.get(k)} for k, v in TIPOS.items()]


def _hoje() -> str:
    h = date.today()
    return f"{h.day} de {MESES[h.month - 1]} de {h.year}"


def _c(el: PropostaIA, k: str) -> list[str]:
    t = ((el.campos or {}).get(k) or {}).get("texto") or f"{ag.LACUNA} {P._CAMPO[k][0].lower()}]"
    return [x for x in t.split("\n") if x.strip()]


def _campos(el: PropostaIA, chaves: list[str]) -> list[Secao]:
    return [Secao(P._CAMPO[k][0], _c(el, k)) for k in chaves]


def _metas(el: PropostaIA) -> Secao:
    linhas = []
    for m in el.metas or []:
        q = m.get("quantidade")
        linhas.append([m.get("descricao") or "—", m.get("indicador") or "—",
                       "—" if m.get("linha_base") in (None, "") else f"{m['linha_base']:g}" if isinstance(m["linha_base"], (int, float)) else str(m["linha_base"]),
                       f"{q:g} {m.get('unidade') or ''}".strip() if isinstance(q, (int, float)) else
                       (str(q) if q else ("—" if m.get("tipo") == "qualitativa" else "[INFORMAR]")),
                       m.get("acoes") or "—", m.get("fonte") or "—"])
    return Secao("Metas, indicadores e ações", [] if linhas else [f"{ag.LACUNA} metas]"],
                 (["Meta", "Indicador", "Linha de base", "Quantidade", "Ações", "Fonte"], linhas) if linhas else None)


def _acoes(el: PropostaIA) -> list[Secao]:
    acoes = (el.declaracoes or {}).get("acoes") or []
    if not acoes:
        return []
    pas = {a["codigo"]: a for a in (el.contexto or {}).get("acoes_pas") or []}
    linhas = []
    for a in acoes:
        q = A.total_quantidade(a)
        linhas.append([A.rotulo(a, el.regra, pas) or "[INFORMAR]", A.forma(a) or "[INFORMAR]", ", ".join(a["cnes"]) or "[INFORMAR]",
                       f"{A.numero(q)} {a['unidade']}" if q and a.get("unidade") else "[INFORMAR]",
                       A.periodo(a) or "[INFORMAR]", ag.brl(A.valor(a)) if A.valor(a) else "[INFORMAR]"])
    return [Secao("Execução das ações", [], (["Ação", "Forma de execução", "CNES", "Quantidade", "Período", "Valor"], linhas))]


def _plano(p: PropostaInvestSUS, el: PropostaIA) -> Secao:
    r = P.regra(el.regra)
    fin = {k: b for k, b, _ in r["finalidades"]}
    linhas = [[x.get("natureza") or "—", x.get("descricao") or "—", fin.get(x.get("finalidade") or "", "—"), ag.brl(x.get("valor"))]
              for x in el.plano or []]
    if not linhas:
        return Secao("Plano de aplicação dos recursos", [f"{ag.LACUNA} despesas e valores do plano de aplicação]"])
    soma = sum(float(x.get("valor") or 0) for x in el.plano or [])
    linhas.append(["", "Total", "", ag.brl(soma)])
    return Secao("Plano de aplicação dos recursos", [f"Valor da proposta (indicado): {ag.brl(ag.valor_da_proposta(p))}."],
                 (["Natureza", "Descrição", "Finalidade na norma", "Valor"], linhas))


def _assinatura(cargo: str, nome: str | None = None) -> Secao:
    return Secao(None, ["", "________________________________________", nome or f"{ag.LACUNA} nome do responsável]", cargo],
                 centro=True)


def montar(tipo: str, p: PropostaInvestSUS, el: PropostaIA, municipio) -> list[Secao]:
    r = P.regra(el.regra)
    mun = f"{municipio.nome}/{municipio.uf}"
    valor = ag.brl(ag.valor_da_proposta(p))
    local = f"{municipio.nome}/{municipio.uf}, {_hoje()}."
    ident = _campos(el, ["identificacao", "municipio_fundo"])
    if tipo == "proposta_tecnica":
        return ident + _campos(el, ["objeto", "diagnostico", "justificativa", "objetivo_geral", "objetivos_especificos",
                                    "publico", "estabelecimentos"]) + [_metas(el)] + _acoes(el) + \
            _campos(el, ["acoes", "resultados"]) + [_plano(p, el)] + \
            _campos(el, ["aplicacao_despesas", "cronograma_execucao", "cronograma_financeiro", "fundamentacao", "vinculo_pms",
                         "vinculo_pas", "documentos"])
    if tipo == "plano_trabalho":
        return ident + _campos(el, ["objeto", "objetivo_geral", "objetivos_especificos", "justificativa"]) + [_metas(el)] + _acoes(el) + \
            _campos(el, ["acoes", "aplicacao_despesas", "estabelecimentos", "cronograma_execucao", "cronograma_financeiro"]) + \
            [_plano(p, el)]
    if tipo == "plano_aplicacao":
        return ident + [_plano(p, el)] + _campos(el, ["aplicacao_despesas", "cronograma_financeiro"]) + \
            [Secao("Vedações da norma", [f"{v[1]} — {P.citar(v[2])['norma']}, {P.citar(v[2])['dispositivo']}"
                                        for v in r["vedacoes"]] or ["Sem vedação específica na base conferida."])]
    if tipo == "justificativa":
        return ident + _campos(el, ["diagnostico", "justificativa", "resultados", "fundamentacao", "vinculo_pms", "vinculo_pas"])
    if tipo == "oficio_cib":
        disp = P.citar(r["disp_cib"]) if r.get("disp_cib") else None
        return [Secao(None, [f"Ofício nº ____/{date.today().year}", local, "",
                             "À Comissão Intergestores Regional (CIR) e à Comissão Intergestores Bipartite (CIB)",
                             f"Assunto: pactuação da proposta nº {p.numero_proposta} — {r['nome']}"]),
                Secao(None, [f"O Município de {mun} encaminha, para pactuação e homologação, a proposta nº {p.numero_proposta}, "
                             f"exercício {p.exercicio}, no valor indicado de {valor}, cuja situação oficial no InvestSUS é "
                             f"“{p.situacao_original or 'não informada'}”.",
                             (f"A exigência decorre de {disp['norma']}, {disp['dispositivo']}: {disp['resumo']}" if disp else "")]),
                *_campos(el, ["objeto", "justificativa", "estabelecimentos"]), _metas(el),
                Secao(None, ["Solicitamos a inclusão em pauta e o envio da resolução para anexação ao InvestSUS."]),
                _assinatura("Secretaria Municipal de Saúde")]
    if tipo == "oficio_parlamentar":
        parl = p.parlamentar.nome if p.parlamentar else f"{ag.LACUNA} parlamentar ou bancada]"
        return [Secao(None, [f"Ofício nº ____/{date.today().year}", local, "", f"A(o) parlamentar {parl}",
                             "Assunto: solicitação de recurso para a saúde do município"]),
                Secao(None, [f"O Município de {mun} solicita apoio para o objeto abaixo, no valor de {valor}, "
                             f"exercício {p.exercicio}."]),
                *_campos(el, ["objeto", "justificativa", "publico", "resultados", "estabelecimentos", "vinculo_pms"]),
                _assinatura("Secretaria Municipal de Saúde")]
    if tipo == "minuta_resolucao":
        return [Secao(None, [f"MINUTA DE RESOLUÇÃO Nº ____/{date.today().year}", f"Conselho Municipal de Saúde de {mun}"], centro=True),
                Secao(None, ["O Plenário do Conselho Municipal de Saúde, em reunião de ____/____/______, no uso de suas competências,",
                             "CONSIDERANDO:", *[f"• {P.citar(k)['norma']}, {P.citar(k)['dispositivo']}: {P.citar(k)['resumo']}"
                                                for k in r["dispositivos"][:8]],
                             f"• a proposta nº {p.numero_proposta}, exercício {p.exercicio}, valor indicado de {valor};", "RESOLVE:",
                             f"Art. 1º Apreciar a proposta nº {p.numero_proposta} — {r['nome']} — e sua compatibilidade com o Plano "
                             "Municipal de Saúde e a Programação Anual de Saúde.",
                             "Art. 2º [INFORMAR: deliberação do Plenário].",
                             "Art. 3º Esta Resolução entra em vigor na data de sua publicação."]),
                *_campos(el, ["objeto", "vinculo_pms", "vinculo_pas"]), _assinatura("Presidência do Conselho Municipal de Saúde"),
                _assinatura("Homologação — Secretaria Municipal de Saúde")]
    if tipo == "declaracoes":
        itens = [f"{ag._REQ[q][0]}: {P.citar(ag._REQ[q][2])['resumo']}" for q in r["requisitos"] if q in ag._REQ]
        if "saldo_bloco" in r["requisitos"]:
            itens.append(f"Saldo do Bloco de Manutenção: {P.citar('P10169_3_V')['resumo']}")
        return [Secao("Declaração", [f"O gestor do Município de {mun}, para fins da proposta nº {p.numero_proposta} ({r['nome']}), declara, "
                                     "sob as penas da lei e após conferência dos documentos que comprovam cada item:"]),
                Secao(None, [f"(   ) {i}" for i in itens] + ["Documentos comprobatórios: [INFORMAR: ato, data e link de cada item].", local]),
                _assinatura("Gestor(a) do SUS municipal")]
    if tipo == "resposta_diligencia":
        d = (el.diligencias or [])[-1]
        return ident[:1] + [Secao("Motivo da diligência", [d["motivo"]]), Secao("Exigência", [d["exigencia"]]),
                            Secao("Resposta do município", d["resposta"].split("\n")),
                            Secao("Correções", d["correcoes"] or ["—"]), Secao("Documentos complementares", d["documentos"] or ["—"]),
                            Secao("Fundamentação", [f"{b['norma']}, {b['dispositivo']}: {b['como_se_aplica']}" for b in d["base_legal"]]
                                  or ["Sem dispositivo da base conferida."]), _assinatura("Secretaria Municipal de Saúde")]
    if tipo == "relatorio_acompanhamento":
        v = el.validacao or {}
        return ident + [Secao("Situação", [f"Status oficial (InvestSUS): {p.situacao_original or 'não informado'}",
                                           f"Fase interna (ERSUS360): {_fase(p)}",
                                           f"Última consulta ao InvestSUS: {p.ultima_consulta_investsus or 'não informada'}",
                                           f"Elaboração: {ESTADOS.get(el.estado, el.estado)} — versão {el.versao}",
                                           f"Validação: {v.get('resultado', 'não executada')}"]),
                        Secao("Pontos da validação", [], (["Item", "Situação", "Detalhe"],
                                                          [[c["titulo"], c["situacao"], c["detalhe"]] for c in v.get("checagens", [])
                                                           if c["situacao"] != "ok"] or [["—", "—", "Sem pendências registradas"]])),
                        Secao("Pareceres", [], (["Data", "Área", "Resultado", "Prazo"],
                                                [[str(x.data_parecer or "—"), x.sigla_area or x.area_responsavel or "—",
                                                  x.resultado.value if x.resultado else "—", str(x.prazo_resposta or "—")]
                                                 for x in p.pareceres] or [["—", "—", "Sem pareceres", "—"]]))]
    if tipo == "relatorio_execucao":
        return ident + [Secao("Execução financeira", [], (["Indicado", "Aprovado", "Empenhado", "Pago", "Executado"], [[
            valor, ag.brl(fed.valor_aprovado_efetivo(p)), ag.brl(p.valor_empenhado), ag.brl(p.valor_pago), ag.brl(p.valor_executado)]])),
            Secao("Execução", [f"Financeira: {p.perc_financeiro or 0:.1f}%".replace(".", ","),
                               f"Física: {p.perc_fisico or 0:.1f}%".replace(".", ",")]),
            Secao("Por natureza de despesa", [], (["Natureza", "Previsto", "Empenhado", "Liquidado", "Pago"], [
                [f"{n.codigo} {n.descricao or ''}", ag.brl(n.valor_previsto), ag.brl(n.valor_empenhado_municipio),
                 ag.brl(n.valor_liquidado), ag.brl(n.valor_pago)] for n in p.naturezas_despesa] or [["Sem naturezas registradas", "", "", "", ""]])),
            _metas(el)]
    raise KeyError(tipo)


ESTADOS = {"em_elaboracao": "Em elaboração", "gerando": "Gerando", "em_revisao": "Em revisão", "aprovada": "Aprovada internamente"}


def _fase(p) -> str:
    return fed.FASES.get(fed.fase_de(p.situacao_normalizada.value if p.situacao_normalizada else None) or "", "Não identificada")


def _rodape(el: PropostaIA) -> str:
    if el.estado == "aprovada":
        return f"Aprovada internamente por {el.aprovado_por} em {el.aprovado_em:%d/%m/%Y}. Versão {el.versao}. ERSUS360."
    return f"MINUTA — versão {el.versao}. {ag.AVISO}"


def docx(titulo: str, sub: str, secoes: list[Secao], rodape: str) -> bytes:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Cm, Pt
    d = Document()
    s = d.sections[0]
    s.page_width, s.page_height = Cm(21), Cm(29.7)
    s.left_margin = s.right_margin = Cm(2.5)
    d.styles["Normal"].font.name, d.styles["Normal"].font.size = "Arial", Pt(11)
    d.add_heading(titulo, 1)
    d.add_paragraph(sub)
    for x in secoes:
        if x.titulo:
            d.add_heading(x.titulo, 2)
        for t in x.paragrafos:
            par = d.add_paragraph(t)
            if x.centro:
                par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if x.tabela:
            tb = d.add_table(rows=1, cols=len(x.tabela[0]))
            tb.style = "Table Grid"
            for i, c in enumerate(x.tabela[0]):
                tb.rows[0].cells[i].text = c
            for ln in x.tabela[1]:
                cs = tb.add_row().cells
                for i, v in enumerate(ln):
                    cs[i].text = str(v)
            for row in tb.rows:
                for c in row.cells:
                    for par in c.paragraphs:
                        for run in par.runs:
                            run.font.size = Pt(9)
    s.footer.paragraphs[0].text = rodape
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def pdf(titulo: str, sub: str, secoes: list[Secao], rodape: str) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=2.2 * cm, rightMargin=2.2 * cm, topMargin=2 * cm, bottomMargin=2.4 * cm,
                            title=titulo, author="ERSUS360")
    ss = getSampleStyleSheet()
    corpo = ParagraphStyle("c", parent=ss["BodyText"], fontSize=10, leading=14)
    centro = ParagraphStyle("ce", parent=corpo, alignment=TA_CENTER)
    cel = ParagraphStyle("cel", parent=corpo, fontSize=8, leading=10)
    rod = ParagraphStyle("r", parent=corpo, fontSize=7, leading=9, textColor=colors.HexColor("#64748b"))

    def t(v):
        return escape(str(v)).replace("\n", "<br/>")

    def pe(canv, dd):
        canv.saveState()
        par = Paragraph(t(rodape), rod)
        _, h = par.wrap(A4[0] - 4.4 * cm - 1.5 * cm, 2 * cm)
        par.drawOn(canv, 2.2 * cm, 1 * cm)
        canv.setFont("Helvetica", 7)
        canv.drawRightString(A4[0] - 2.2 * cm, 1 * cm, f"pág. {dd.page}")
        canv.restoreState()

    els = [Paragraph(t(titulo), ss["Heading1"]), Paragraph(t(sub), corpo), Spacer(1, 6)]
    larg = A4[0] - 4.4 * cm
    for x in secoes:
        if x.titulo:
            els.append(Paragraph(t(x.titulo), ss["Heading3"]))
        els += [Paragraph(t(v), centro if x.centro else corpo) if v else Spacer(1, 10) for v in x.paragrafos]
        if x.tabela:
            cols, linhas = x.tabela
            tb = Table([[Paragraph(f"<b>{t(c)}</b>", cel) for c in cols]] + [[Paragraph(t(v), cel) for v in ln] for ln in linhas],
                       repeatRows=1, colWidths=[larg / len(cols)] * len(cols))
            tb.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
                                    ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#94a3b8")),
                                    ("VALIGN", (0, 0), (-1, -1), "TOP")]))
            els += [Spacer(1, 4), tb]
        els.append(Spacer(1, 8))
    doc.build(els, onFirstPage=pe, onLaterPages=pe)
    return buf.getvalue()


def gerar(tipo: str, formato: str, p: PropostaInvestSUS, el: PropostaIA, municipio) -> tuple[bytes, str, str]:
    titulo = TIPOS[tipo]
    sub = f"{municipio.nome}/{municipio.uf} · Proposta {p.numero_proposta} · Exercício {p.exercicio or '—'} · {datetime.now():%d/%m/%Y}"
    secoes = montar(tipo, p, el, municipio)
    return ({"pdf": pdf, "docx": docx}[formato](titulo, sub, secoes, _rodape(el)), MIME[formato],
            f"{tipo.replace('_', '-')}-{p.numero_proposta}.{formato}")
