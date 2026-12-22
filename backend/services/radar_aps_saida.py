"""Radar APS — desenho dos documentos em Word, PDF e Excel a partir de um conteúdo único. Nada é calculado aqui."""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field, fields, is_dataclass, replace
from xml.sax.saxutils import escape

MIME = {"pdf": "application/pdf", "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}


@dataclass
class Tabela:
    colunas: list[str]
    linhas: list[list]
    pesos: list[float] | None = None       # largura relativa das colunas
    nome: str = ""                         # nome da planilha no Excel


@dataclass
class Secao:
    titulo: str | None = None
    paragrafos: list[str] = field(default_factory=list)
    itens: list[str] = field(default_factory=list)            # lista numerada
    tabela: Tabela | None = None
    notas: list[str] = field(default_factory=list)            # depois da tabela
    paisagem: bool = False                                     # página deitada
    alinhamento: str = "esquerda"                              # esquerda | centro | direita
    imagens: list[tuple[bytes, str]] = field(default_factory=list)   # (PNG ou JPEG, legenda), depois da tabela; fora do Excel


@dataclass
class Documento:
    titulo: str
    subtitulo: str
    secoes: list[Secao]
    rodape: str
    oficio: bool = False                                       # ofício não leva título de relatório


def _txt(v) -> str:
    if v is None or v == "":
        return "—"
    if isinstance(v, float):
        return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if isinstance(v, int) and not isinstance(v, bool):
        return f"{v:,}".replace(",", ".")
    return str(v)


def _pesos(t: Tabela) -> list[float]:
    p = t.pesos or [1] * len(t.colunas)
    return [x / sum(p) for x in p]


def _caber(img: bytes, larg: float, alt: float) -> tuple[float, float]:
    """Largura e altura, em cm, para a imagem caber no espaço sem deformar."""
    from PIL import Image
    w, h = Image.open(io.BytesIO(img)).size
    e = min(larg / w, alt / h)
    return w * e, h * e


def docx(d: Documento) -> bytes:
    from docx import Document
    from docx.enum.section import WD_ORIENT, WD_SECTION
    from docx.enum.text import WD_ALIGN_PARAGRAPH as AL
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor
    w = Document()
    w.core_properties.title, w.core_properties.author = d.titulo, "ERSUS360"
    n = w.styles["Normal"]
    n.font.name, n.font.size, n.paragraph_format.space_after = "Arial", Pt(11), Pt(6)
    for i, tam in ((1, 16), (2, 13)):
        h = w.styles[f"Heading {i}"]
        h.font.name, h.font.size, h.font.color.rgb = "Arial", Pt(tam), RGBColor(0x0F, 0x2A, 0x4A)
        fontes = h.element.rPr.rFonts
        for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):   # o tema do Word venceria a fonte escolhida
            fontes.attrib.pop(qn(a), None)
    s = w.sections[0]
    s.page_width, s.page_height = Cm(21), Cm(29.7)
    s.left_margin = s.right_margin = Cm(2.3)
    s.top_margin = s.bottom_margin = Cm(2.2)
    s.footer.paragraphs[0].text = d.rodape
    for r in s.footer.paragraphs[0].runs:
        r.font.size = Pt(8)
    deitada = False
    if not d.oficio:
        w.add_heading(d.titulo, 1)
        w.add_paragraph(d.subtitulo)
    al = {"esquerda": AL.LEFT, "centro": AL.CENTER, "direita": AL.RIGHT}
    for x in d.secoes:
        if x.paisagem != deitada:
            s = w.add_section(WD_SECTION.NEW_PAGE)
            s.orientation = WD_ORIENT.LANDSCAPE if x.paisagem else WD_ORIENT.PORTRAIT
            s.page_width, s.page_height = s.page_height, s.page_width
            s.left_margin = s.right_margin = Cm(1.6 if x.paisagem else 2.3)
            deitada = x.paisagem
        if x.titulo:
            w.add_heading(x.titulo, 2)
        for t in x.paragrafos:
            w.add_paragraph(t).alignment = al[x.alinhamento]
        for i, t in enumerate(x.itens, 1):
            p = w.add_paragraph(f"{i}. {t}")
            p.paragraph_format.left_indent, p.paragraph_format.first_line_indent = Cm(0.8), Cm(-0.6)
        if x.tabela:
            largura = 29.7 - 3.2 if deitada else 21 - 4.6
            pesos = _pesos(x.tabela)
            linhas = [x.tabela.colunas, *x.tabela.linhas]
            tb = w.add_table(rows=len(linhas), cols=len(pesos))
            tb.style, tb.autofit = "Table Grid", False
            for coluna, p in zip(tb.columns, pesos):
                coluna.width = Cm(largura * p)
            cab = OxmlElement("w:tblHeader")                           # repete o cabeçalho em cada página
            cab.set(qn("w:val"), "true")
            tb.rows[0]._tr.get_or_add_trPr().append(cab)
            for i, (row, ln) in enumerate(zip(tb.rows, linhas)):
                for c, v, p in zip(row.cells, ln, pesos):
                    c.width = Cm(largura * p)
                    r = c.paragraphs[0].add_run(_txt(v))
                    r.font.size, r.bold = Pt(8 if deitada else 9), i == 0
                    c.paragraphs[0].paragraph_format.space_after = Pt(0)
                    if i == 0:
                        f = OxmlElement("w:shd")
                        for a, b in (("val", "clear"), ("color", "auto"), ("fill", "E2E8F0")):
                            f.set(qn(f"w:{a}"), b)
                        c._tc.get_or_add_tcPr().append(f)
            w.add_paragraph().paragraph_format.space_after = Pt(2)
        for img, legenda in x.imagens:
            lg, at = _caber(img, 26.3 if deitada else 16.2, 14.2 if deitada else 9.5)
            p = w.add_paragraph()
            p.alignment, p.paragraph_format.keep_with_next, p.paragraph_format.space_after = AL.CENTER, bool(legenda), Pt(2)
            p.add_run().add_picture(io.BytesIO(img), width=Cm(lg), height=Cm(at))
            if legenda:
                p = w.add_paragraph()
                p.alignment = AL.CENTER
                p.add_run(legenda).font.size = Pt(9)
        for t in x.notas:
            for r in w.add_paragraph(t).runs:
                r.font.size = Pt(9)
    buf = io.BytesIO()
    w.save(buf)
    return buf.getvalue()


def pdf(d: Documento) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import BaseDocTemplate, Frame, Image, KeepTogether, NextPageTemplate, PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle
    buf, navy = io.BytesIO(), colors.HexColor("#0f2a4a")
    ss = getSampleStyleSheet()
    corpo = ParagraphStyle("c", parent=ss["BodyText"], fontSize=10, leading=14)
    al = {k: ParagraphStyle(k, parent=corpo, alignment=v) for k, v in (("esquerda", TA_LEFT), ("centro", TA_CENTER), ("direita", TA_RIGHT))}
    item = ParagraphStyle("i", parent=corpo, leftIndent=16, firstLineIndent=-14)
    cel = ParagraphStyle("cel", parent=corpo, fontSize=8, leading=10)
    nota = ParagraphStyle("n", parent=corpo, fontSize=8.5, leading=11)
    leg = ParagraphStyle("leg", parent=nota, alignment=TA_CENTER)
    h1 = ParagraphStyle("h1", parent=ss["Heading1"], fontSize=15, leading=19, textColor=navy)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], keepWithNext=1, fontSize=12, leading=15, textColor=navy)
    rod = ParagraphStyle("r", parent=corpo, fontSize=7, leading=9, textColor=colors.HexColor("#5b6b80"))

    def margem(larg: float) -> float:
        return (1.6 if larg > A4[0] + 1 else 2.2) * cm

    def t(v) -> str:
        return escape(_txt(v)).replace("\n", "<br/>")

    def pe(canv, dd):
        larg = canv._pagesize[0]
        mg = margem(larg)
        canv.saveState()
        par = Paragraph(t(d.rodape), rod)
        par.wrap(larg - 2 * mg - 1.5 * cm, 2 * cm)
        par.drawOn(canv, mg, 0.9 * cm)
        canv.setFont("Helvetica", 7)
        canv.drawRightString(larg - mg, 0.9 * cm, f"pág. {dd.page}")
        canv.restoreState()

    def modelo(nome, tam):
        mg = margem(tam[0])
        return PageTemplate(id=nome, pagesize=tam, onPage=pe, frames=[Frame(mg, 2 * cm, tam[0] - 2 * mg, tam[1] - 4 * cm, 0, 0, 0, 0)])

    doc = BaseDocTemplate(buf, pagesize=A4, title=d.titulo, author="ERSUS360", pageTemplates=[modelo("em_pe", A4), modelo("deitada", landscape(A4))])
    deitada = False
    els = [] if d.oficio else [Paragraph(t(d.titulo), h1), Paragraph(t(d.subtitulo), corpo), Spacer(1, 6)]
    for x in d.secoes:
        if x.paisagem != deitada:
            deitada = x.paisagem
            els += [NextPageTemplate("deitada" if deitada else "em_pe"), PageBreak()]
        if x.titulo:
            els.append(Paragraph(t(x.titulo), h2))
        els += [Paragraph(t(v), al[x.alinhamento]) if v else Spacer(1, 10) for v in x.paragrafos]
        els += [Paragraph(f"{i}. {t(v)}", item) for i, v in enumerate(x.itens, 1)]
        if x.tabela:
            larg = A4[1] if deitada else A4[0]
            larg -= 2 * margem(larg)
            tb = Table([[Paragraph(f"<b>{t(c)}</b>", cel) for c in x.tabela.colunas]] + [[Paragraph(t(v), cel) for v in ln] for ln in x.tabela.linhas],
                       repeatRows=1, splitInRow=1, colWidths=[larg * p for p in _pesos(x.tabela)])
            tb.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                    ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#94a3b8")),
                                    ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]))
            els += [Spacer(1, 4), tb, Spacer(1, 4)]
        for img, legenda in x.imagens:
            lg, at = _caber(img, 26.3 if deitada else 16.2, 14.2 if deitada else 9.5)
            els.append(KeepTogether([Image(io.BytesIO(img), lg * cm, at * cm)] + ([Paragraph(t(legenda), leg)] if legenda else []) + [Spacer(1, 6)]))
        els += [Paragraph(t(v), nota) for v in x.notas]
        els.append(Spacer(1, 8))
    doc.build(els)
    return buf.getvalue()


def _seguro(v: str) -> str:
    """Texto que começa com =, +, - ou @ não pode virar fórmula no Excel."""
    return "'" + v if len(v) > 1 and v[0] in "=+-@" else v


def xlsx(d: Documento) -> bytes:
    """Texto na primeira planilha e cada tabela em planilha própria, com número como número."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    ws = wb.active
    ws.title = "Texto"
    ws.column_dimensions["A"].width = 110
    quebra = Alignment(wrap_text=True, vertical="top")

    def linha(v, negrito=False, tam=11):
        ws.append([_seguro(v)])
        c = ws.cell(ws.max_row, 1)
        c.font, c.alignment = Font(bold=negrito, size=tam), quebra

    linha(d.titulo, True, 14)
    linha(d.subtitulo)
    usados = {"Texto"}
    for k, x in enumerate(d.secoes, 1):
        if x.titulo:
            linha(x.titulo, True, 12)
        for p in x.paragrafos:
            if p:
                linha(p)
        for i, p in enumerate(x.itens, 1):
            linha(f"{i}. {p}")
        if x.tabela:
            base = nome = "".join(c for c in (x.tabela.nome or x.titulo or f"Tabela {k}") if c not in "[]:*?/\\'")[:28].strip()
            n = 1
            while nome in usados:
                n += 1
                nome = f"{base} {n}"
            usados.add(nome)
            linha(f"Tabela na planilha “{nome}”.")
            t = wb.create_sheet(nome)
            t.append(x.tabela.colunas)
            for c in t[1]:
                c.font, c.fill, c.alignment = Font(bold=True), PatternFill("solid", fgColor="E2E8F0"), quebra
            for ln in x.tabela.linhas:
                t.append([v if isinstance(v, (int, float)) else _seguro(_txt(v)) for v in ln])
                for c in t[t.max_row]:
                    c.alignment = quebra
                    if isinstance(c.value, float):
                        c.number_format = "#,##0.00"
            t.freeze_panes = "A2"
            for i, p in enumerate(_pesos(x.tabela), 1):
                t.column_dimensions[get_column_letter(i)].width = max(12, min(60, round(p * 150)))
        for p in x.notas:
            linha(p)
    linha(d.rodape)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _limpo(v):
    """Texto colado do Word traz caracteres de controle que o Word e o Excel recusam: quebra vira linha nova, o resto sai."""
    if isinstance(v, str):
        return re.sub(r"[\x00-\x08\x0e-\x1f\ud800-\udfff\ufffe\uffff]", "", re.sub(r"[\x0b\x0c]", "\n", v))
    if isinstance(v, (list, tuple)):
        return [_limpo(x) for x in v]
    if is_dataclass(v):
        return replace(v, **{f.name: _limpo(getattr(v, f.name)) for f in fields(v)})
    return v


def gerar(d: Documento, formato: str) -> bytes:
    return {"docx": docx, "pdf": pdf, "xlsx": xlsx}[formato](_limpo(d))
