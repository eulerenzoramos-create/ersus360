"""
Faixas oficiais (campo 30, "Parâmetro") de cada indicador do Componente Qualidade, lidas nas fichas técnicas do
Ministério da Saúde em 19/12/2026 (links em services/siaps_catalogo.py).

As fichas B1–B6 são a versão de maio/2026 (as faixas de B3 e B5 mudaram nessa versão). Por isso as faixas só são
mostradas a partir do 2º quadrimestre de 2026: antes disso valeria a ficha da época, que não está cadastrada.
A classificação exibida no sistema é sempre a publicada pelo SIAPS; as faixas servem de referência e meta.
"""
from __future__ import annotations

VALE_DESDE = "2026Q2"
LIDO_EM = "2026-12-19"
ORDEM = ("regular", "suficiente", "bom", "otimo")

# (classe, mínimo, inclui mínimo, máximo, inclui máximo) — None = sem limite
Faixa = tuple[str, float | None, bool, float | None, bool]


def _crescente(suf: float, bom: float, otimo: float) -> tuple[Faixa, ...]:
    return (("otimo", otimo, False, None, False), ("bom", bom, False, otimo, True),
            ("suficiente", suf, False, bom, True), ("regular", None, False, suf, True))


_PADRAO = _crescente(25, 50, 75)
_ACESSO: tuple[Faixa, ...] = (("otimo", 50, False, 70, True), ("bom", 30, False, 50, True),
                              ("suficiente", 10, False, 30, True), ("regular", None, False, 10, True),
                              ("regular", 70, False, None, False))
FAIXAS: dict[str, tuple[Faixa, ...]] = {
    "C1": _ACESSO, "R1": _ACESSO,
    **{c: _PADRAO for c in ("C2", "C3", "C4", "C5", "C6", "C7", "B2", "R2", "R3", "R4", "R5", "R6",
                            "CR1", "CR2", "CR3", "CR4", "P1", "P2", "P3", "P4", "P5", "P6")},
    "B1": _crescente(0.25, 0.75, 1.25), "B4": _crescente(0.25, 0.5, 1), "B6": _crescente(3, 6, 8),
    "B3": (("otimo", 3, True, 10, False), ("bom", 10, True, 12, False), ("suficiente", 12, True, 14, False),
           ("regular", None, False, 3, False), ("regular", 14, True, None, False)),
    "B5": (("otimo", 65, True, 85, True), ("bom", 55, True, 65, False), ("suficiente", 40, True, 55, False),
           ("regular", None, False, 40, False), ("regular", 85, False, None, False)),
    "M1": _crescente(1, 2, 3), "M2": _crescente(1, 2.5, 5),
}


def _dentro(v: float, f: Faixa) -> bool:
    _c, a, ia, b, ib = f
    return (a is None or v > a or (ia and v == a)) and (b is None or v < b or (ib and v == b))


def classificar(codigo: str, valor: float | None) -> str | None:
    if valor is None or codigo not in FAIXAS:
        return None
    return next((f[0] for f in FAIXAS[codigo] if _dentro(valor, f)), None)


def _n(v: float) -> str:
    return f"{v:g}".replace(".", ",")


def _texto(f: Faixa) -> str:
    _c, a, ia, b, ib = f
    if a is None:
        return f"{'até' if ib else 'menos de'} {_n(b)}"
    if b is None:
        return f"{_n(a)} ou mais" if ia else f"mais de {_n(a)}"
    return f"{'de' if ia else 'mais de'} {_n(a)} {'até' if ib else 'a menos de'} {_n(b)}"


def textos(codigo: str, quadrimestre: str) -> dict[str, str] | None:
    """{"otimo": "mais de 75", …} ou None quando a faixa do período não está cadastrada."""
    if codigo not in FAIXAS or quadrimestre < VALE_DESDE:
        return None
    saida: dict[str, str] = {}
    for f in FAIXAS[codigo]:
        saida[f[0]] = f"{saida[f[0]]} ou {_texto(f)}" if f[0] in saida else _texto(f)
    return saida
