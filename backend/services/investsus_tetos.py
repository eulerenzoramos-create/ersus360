"""
InvestSUS — tetos municipais de emendas (PAP/MAC) e saldo remanescente.

Fonte única dos tetos: planilhas oficiais publicadas pelo Fundo Nacional de Saúde
(portalfns.saude.gov.br). Nada aqui é estimado: se a planilha não puder ser lida, o
teto fica "não disponível". O consumo do teto vem das propostas já gravadas no
InvestSUS 360 (is_propostas), uma única etapa de valor por proposta.

Regras de 2026 (conferidas no texto das portarias em 28/10/2026):

* Emendas individuais (RP 6) — Portaria GM/MS nº 10.297/2026
  - PAP (art. 16–17): até 100% do somatório dos incentivos repassados em 2025 nas
    ações do PAP e de ACS; +20% para município com IVS > 0,3 (art. 17, par. único).
  - MAC (art. 22–23): SAMU + Teto MAC total da Portaria GM/MS nº 10.146/2026, com
    acréscimos cumulativos (art. 23, I, "d"): produção FAEC, Amazônia Legal +30% e
    IVS > 0,3 com capacidade instalada em MAC +20%.
* Emendas coletivas (RP 7 bancada e RP 8 comissão) — Portaria GM/MS nº 8.283/2025,
  redação da Portaria GM/MS nº 10.352/2026
  - PAP (art. 30, par. único) e MAC (art. 31, § 1º) "limitados, cumulativamente":
    bancada e comissão dividem UM único teto.
  - MAC com os mesmos acréscimos FAEC / Amazônia Legal 30% / IVS 20% (art. 31, § 1º, I–III).
* Os tetos alcançam só o custeio "Incremento Temporário": ação 2E89 (PAP) e 2E90
  (MAC), GND 3. Investimento (estruturação, obras, equipamentos) não consome teto.
* Individuais e coletivas têm metodologias e planilhas distintas (Cartilha de
  Emendas PLOA 2026, p. 17): os dois tetos são independentes.
"""
from __future__ import annotations

import hashlib
import io
import logging
import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Iterable

from services import investsus_federal as fed

logger = logging.getLogger(__name__)

EXERCICIO_PADRAO = 2026

SITUACAO_CONFIRMADO = "confirmado"
SITUACAO_PENDENTE = "pendente_validacao"
SITUACAO_NAO_DISPONIVEL = "nao_disponivel"

PORTAL_FNS = "https://portalfns.saude.gov.br"
_PAGINA_INDIVIDUAIS = (f"{PORTAL_FNS}/emendas-individuais-confira-o-cronograma-e-a-portaria-"
                       "gm-ms-no-10-297-de-27-de-fevereiro-de-2026/")
_PAGINA_COLETIVAS = (f"{PORTAL_FNS}/emendas-coletivas-confira-o-cronograma-e-a-portaria-"
                     "gm-ms-no-10-352-de-17-de-marco-de-2026/")


@dataclass(frozen=True)
class FonteTeto:
    categoria: str
    grupo: str           # individual | coletiva
    componente: str      # pap | mac
    rotulo: str
    url_planilha: str
    url_pagina: str
    data_publicacao: date
    documento: str
    regra: str


FONTES: dict[int, dict[str, FonteTeto]] = {
    2026: {
        "individual_pap": FonteTeto(
            "individual_pap", "individual", "pap", "Emendas individuais (RP 6) — PAP",
            f"{PORTAL_FNS}/wp-content/uploads/2026/03/Teto_PAP_PortalFNS.xlsx",
            _PAGINA_INDIVIDUAIS, date(2026, 3, 3),
            "Portaria GM/MS nº 10.297, de 27/02/2026, arts. 16 e 17 — planilha SAPS/CGFAP",
            "Até 100% do somatório dos incentivos repassados em 2025 nas ações do PAP e de "
            "ACS (art. 17); acréscimo de 20% para IVS > 0,3 (art. 17, parágrafo único). A "
            "planilha publica o valor final do limite; o ERSUS360 não reaplica acréscimos.",
        ),
        "individual_mac": FonteTeto(
            "individual_mac", "individual", "mac", "Emendas individuais (RP 6) — MAC",
            f"{PORTAL_FNS}/wp-content/uploads/2026/03/Teto_MAC_PortalFNS.xlsx",
            _PAGINA_INDIVIDUAIS, date(2026, 3, 3),
            "Portaria GM/MS nº 10.297, de 27/02/2026, arts. 22 e 23; Teto MAC da Portaria "
            "GM/MS nº 10.146/2026 — planilha SAES/DRAC/CGOF",
            "SAMU + Teto MAC total (Portaria GM/MS nº 10.146/2026), com acréscimos cumulativos "
            "(art. 23, I, a–d): produção FAEC, Amazônia Legal +30% e IVS > 0,3 com capacidade "
            "instalada em MAC +20%. A planilha publica o valor por CNES (demonstrativo da "
            "produção MAC 01–12/2025) e não discrimina se os acréscimos já estão somados.",
        ),
        "coletiva_pap": FonteTeto(
            "coletiva_pap", "coletiva", "pap", "Emendas coletivas (RP 7 + RP 8) — PAP",
            f"{PORTAL_FNS}/wp-content/uploads/2026/03/SAPS_TETO_COLETIVAS_2026_Portal.xlsx",
            _PAGINA_COLETIVAS, date(2026, 3, 20),
            "Portaria GM/MS nº 8.283/2025, art. 30, parágrafo único (redação da Portaria "
            "GM/MS nº 10.352, de 17/03/2026) — planilha SAPS/CGFAP",
            "Bancada e comissão limitadas, cumulativamente, a até 100% do somatório dos "
            "incentivos repassados em 2025 nas ações do PAP (teto único para RP 7 + RP 8).",
        ),
        "coletiva_mac": FonteTeto(
            "coletiva_mac", "coletiva", "mac", "Emendas coletivas (RP 7 + RP 8) — MAC",
            f"{PORTAL_FNS}/wp-content/uploads/2026/03/Teto_MAC_PortalFNS-3-1.xlsx",
            _PAGINA_COLETIVAS, date(2026, 3, 20),
            "Portaria GM/MS nº 8.283/2025, art. 31, § 1º (redação da Portaria GM/MS nº "
            "10.352, de 17/03/2026) — planilha SAES/DRAC/CGOF",
            "Bancada e comissão limitadas, cumulativamente, a até 100% do Teto MAC do "
            "exercício, com acréscimos FAEC, Amazônia Legal +30% e IVS > 0,3 com capacidade "
            "instalada +20% (art. 31, § 1º, I–III). Teto único para RP 7 + RP 8. A planilha "
            "não discrimina se os acréscimos já estão somados.",
        ),
    },
}

# MAC: a planilha traz o valor-base por CNES sem dizer se os acréscimos do art. 23/31
# já estão somados — o valor publicado é exibido, mas o limite efetivo fica pendente.
_PENDENCIA_ACRESCIMOS_MAC = (
    "Valor publicado pelo FNS confirmado. Pendente de validação: a planilha não informa se os "
    "acréscimos de Amazônia Legal (+30%) e IVS (+20%) já estão incluídos. Conferir o limite "
    "efetivo em Ambiente Parlamentar → Relatórios → Consultar PAP ou MAC, ou no InvestSUS "
    "ao selecionar o componente Incremento MAC."
)


def fontes_do_exercicio(exercicio: int) -> dict[str, FonteTeto]:
    return FONTES.get(exercicio, {})


# ── Leitura das planilhas ─────────────────────────────────────────────────────

class PlanilhaInvalida(ValueError):
    pass


def _num(v: Any) -> float | None:
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if not re.fullmatch(r"-?[\d.,]+", s):
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _ibge6(v: Any) -> str:
    d = re.sub(r"\D", "", str(v if v is not None else ""))
    return d[:6]


def _cabecalho(linhas: list[tuple]) -> tuple[int, dict[str, int]] | None:
    """Linha de cabeçalho: a primeira (até a 25ª) com uma célula exatamente "IBGE"."""
    for i, linha in enumerate(linhas[:25]):
        nomes = [fed._norm(c) for c in linha]
        if "ibge" not in nomes:
            continue
        col: dict[str, int] = {"ibge": nomes.index("ibge")}
        for j, n in enumerate(nomes):
            if n == "cnes":
                col["cnes"] = j
            elif n == "ivs":
                col["ivs"] = j
            elif n.startswith("ds_estabelecimento") or n.startswith("secretarias municipais") \
                    or n in ("municipio", "municipios"):
                col.setdefault("nome", j)
            if n.startswith("vl ") or n.startswith("valor"):
                col["valor"] = j  # a última coluna de valor da linha
        if "valor" in col:
            return i, col
    return None


def _linhas_do_municipio(planilha: bytes, ibge6: str) -> list[dict]:
    try:
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(planilha), read_only=True, data_only=True)
    except Exception as exc:  # noqa: BLE001 — arquivo corrompido ou não-xlsx
        raise PlanilhaInvalida(f"arquivo não é uma planilha xlsx legível ({exc.__class__.__name__})")
    achados: list[dict] = []
    abas_lidas = 0
    try:
        for ws in wb.worksheets:
            linhas = list(ws.iter_rows(values_only=True))
            cab = _cabecalho(linhas)
            if not cab:
                continue
            abas_lidas += 1
            i_cab, col = cab
            for n_linha, linha in enumerate(linhas[i_cab + 1:], start=i_cab + 2):
                if col["ibge"] >= len(linha) or _ibge6(linha[col["ibge"]]) != ibge6:
                    continue
                valor = _num(linha[col["valor"]]) if col["valor"] < len(linha) else None
                if valor is None:
                    continue

                def cel(nome: str):
                    j = col.get(nome)
                    return linha[j] if j is not None and j < len(linha) else None

                achados.append({
                    "aba": ws.title, "linha": n_linha, "valor": valor,
                    "cnes": (str(cel("cnes")).strip().zfill(7) if cel("cnes") not in (None, "") else None),
                    "nome": (str(cel("nome")).strip() if cel("nome") else None),
                    "ivs": _num(cel("ivs")),
                    "entidade_sem_fins_lucrativos": "filantr" in fed._norm(ws.title),
                })
    finally:
        wb.close()
    if not abas_lidas:
        raise PlanilhaInvalida("nenhuma aba com colunas IBGE e VALOR — o leiaute da planilha mudou")
    return achados


def extrair_teto(fonte: FonteTeto, planilha: bytes, ibge6: str) -> dict:
    """Valor do município numa planilha do FNS. PAP: uma linha por município.
    MAC: uma linha por CNES (secretaria municipal + entidades sem fins lucrativos
    sob gestão municipal) — o teto do município é a soma dos CNES."""
    linhas = _linhas_do_municipio(planilha, ibge6)
    if not linhas:
        return {"valor": None, "situacao": SITUACAO_NAO_DISPONIVEL,
                "erro": f"IBGE {ibge6} não consta da planilha oficial", "detalhes": {}}
    if fonte.componente == "pap":
        if len(linhas) > 1:
            return {"valor": None, "situacao": SITUACAO_PENDENTE,
                    "erro": f"{len(linhas)} linhas para o IBGE {ibge6} na planilha PAP — conferir manualmente",
                    "detalhes": {"linhas": linhas}}
        ln = linhas[0]
        return {"valor": ln["valor"], "situacao": SITUACAO_CONFIRMADO, "erro": None,
                "detalhes": {"aba": ln["aba"], "linha": ln["linha"], "ivs": ln["ivs"], "municipio": ln["nome"]}}
    cnes = [{"cnes": ln["cnes"], "estabelecimento": ln["nome"], "valor": ln["valor"],
             "entidade_sem_fins_lucrativos": ln["entidade_sem_fins_lucrativos"],
             "aba": ln["aba"], "linha": ln["linha"]} for ln in linhas]
    return {"valor": round(sum(c["valor"] for c in cnes), 2), "situacao": SITUACAO_PENDENTE,
            "erro": None, "detalhes": {"cnes": cnes, "observacao": _PENDENCIA_ACRESCIMOS_MAC}}


async def baixar_planilha(url: str) -> tuple[bytes, str | None]:
    import httpx
    async with httpx.AsyncClient(timeout=90, follow_redirects=True,
                                 headers={"User-Agent": "ERSUS360/1.0 (consulta de tetos FNS)"}) as cli:
        r = await cli.get(url)
        r.raise_for_status()
        if not r.content.startswith(b"PK"):
            raise PlanilhaInvalida("o FNS não devolveu um arquivo xlsx")
        return r.content, r.headers.get("last-modified")


async def consultar_tetos(ibge: str, exercicio: int = EXERCICIO_PADRAO) -> list[dict]:
    """Baixa as planilhas oficiais do exercício e devolve um resultado por categoria
    (com erro registrado, nunca com valor inventado, quando a leitura falha)."""
    ibge6 = _ibge6(ibge)
    saida = []
    for fonte in fontes_do_exercicio(exercicio).values():
        base = {"categoria": fonte.categoria, "exercicio": exercicio, "url_planilha": fonte.url_planilha,
                "url_pagina": fonte.url_pagina, "documento": fonte.documento,
                "data_publicacao": fonte.data_publicacao, "arquivo_modificado_em": None, "hash_sha256": None}
        try:
            conteudo, modificado = await baixar_planilha(fonte.url_planilha)
            base.update(arquivo_modificado_em=modificado, hash_sha256=hashlib.sha256(conteudo).hexdigest())
            base.update(extrair_teto(fonte, conteudo, ibge6))
        except Exception as exc:  # noqa: BLE001 — falha de rede/leiaute vira "não disponível"
            logger.warning("Teto %s (%s): %s", fonte.categoria, ibge6, exc)
            base.update(valor=None, situacao=SITUACAO_NAO_DISPONIVEL, detalhes={},
                        erro=f"Falha ao ler a planilha oficial: {exc}")
        saida.append(base)
    return saida


# ── Consumo do teto pelas propostas ───────────────────────────────────────────

_SITUACOES_SEM_CONSUMO = {"cancelada", "rejeitada"}

_MOD_GRUPO = {"rp6": "individual", "rp7": "coletiva", "rp8": "coletiva", "programa": "programa"}


def _desc(campo: Any) -> str:
    if isinstance(campo, dict):
        return str(campo.get("descricao") or campo.get("nome") or "")
    return str(campo or "")


def tipo_oficial(p: Any) -> dict:
    """Classificação oficial gravada na última sincronização com a lista do InvestSUS
    (payload bruto de /api/propostas/paginado): tipoRecurso (EMENDA/PROGRAMA) e
    tipoProposta (INCREMENTO PAP, CUSTEIO MAC...). Vazio quando a proposta não veio da lista."""
    raw = getattr(p, "payload_original", None)
    if not isinstance(raw, dict):
        return {"tipo_recurso": None, "tipo_proposta": None}
    return {"tipo_recurso": _desc(raw.get("tipoRecurso")) or None,
            "tipo_proposta": _desc(raw.get("tipoProposta")) or None}


def _texto_proposta(p: Any) -> str:
    prog = getattr(p, "programa", None)
    partes = [getattr(p, c, None) for c in ("acao_orcamentaria", "componente", "bloco_financiamento",
                                            "finalidade", "tipo_objeto", "objeto")]
    partes.append(getattr(prog, "nome", None) if prog else None)
    partes.append(tipo_oficial(p)["tipo_proposta"])  # tipo oficial do InvestSUS (ex.: INCREMENTO PAP)
    return fed._norm(" | ".join(str(x) for x in partes if x))


def area_financiamento(*textos: Any) -> str:
    """'pap' | 'mac' | 'outros' — lida do texto oficial (tipo da proposta, ação, programa,
    objeto). Regra dinâmica: um programa novo entra na área certa sem mudar o código;
    o que não for PAP nem MAC fica em 'outros' (nunca presumido)."""
    t = fed._norm(" | ".join(str(x) for x in textos if x))
    if re.search(r"2e90|\bmac\b|media e alta|alta complexidade|especializada", t):
        return "mac"
    if re.search(r"2e89|\bpap\b|\baps\b|atencao primaria|atencao basica", t):
        return "pap"
    return "outros"


def categoria_investsus(tipo_proposta: Any) -> str:
    """Categorias do gráfico da tela Propostas do InvestSUS: incremento_mac | incremento_pap | outros."""
    t = fed._norm(tipo_proposta)
    if "incremento" in t and re.search(r"\bmac\b|media e alta", t):
        return "incremento_mac"
    if "incremento" in t and re.search(r"\bpap\b|primaria", t):
        return "incremento_pap"
    return "outros"


def componente_do_teto(p: Any) -> str:
    """'pap' | 'mac' (custeio Incremento Temporário) | 'nao_consome' | 'a_classificar'."""
    t = _texto_proposta(p)
    fin = fed._norm(getattr(p, "tipo_financiamento", None))
    if "2e89" in t:
        return "pap"
    if "2e90" in t:
        return "mac"
    if fin == "investimento":
        return "nao_consome"
    if "incremento" in t:
        if re.search(r"primaria|\bpap\b|\baps\b|atencao basica", t):
            return "pap"
        if re.search(r"especializada|\bmac\b|media e alta|hospitalar|ambulatorial", t):
            return "mac"
    comp = fed._norm(getattr(p, "componente", None))
    if comp in ("pap", "mac") and fin in ("", "custeio"):
        return comp
    if fin != "custeio" and re.search(r"estruturacao|equipamento|construcao|ampliacao|reforma|veiculo|obra", t):
        return "nao_consome"
    return "a_classificar"


def valor_comprometido(p: Any) -> tuple[float, str]:
    """Um único estágio por proposta — nunca indicado + aprovado + empenhado + pago somados.
    Aprovado; se ainda não aprovado, valor da proposta; se ainda não cadastrada, indicado."""
    for campo, rotulo in (("valor_aprovado", "aprovado"), ("valor_proposta", "proposta"),
                          ("valor_indicado", "indicado")):
        v = fed.valor_aprovado_efetivo(p) if campo == "valor_aprovado" else float(getattr(p, campo, 0) or 0)
        if v > 0:
            return v, rotulo
    return 0.0, "sem_valor"


def _sit(p: Any) -> str:
    s = getattr(p, "situacao_normalizada", None)
    return getattr(s, "value", s) or ""


def _iso(v: Any) -> str | None:
    return v.isoformat() if isinstance(v, (date, datetime)) else (str(v) if v else None)


def _linha(p: Any, modalidade: str) -> dict:
    v, estagio = valor_comprometido(p)
    sit = _sit(p)
    of = tipo_oficial(p)
    return {"id": p.id, "numero_proposta": p.numero_proposta, "modalidade": modalidade,
            "situacao": sit, "fase": fed.fase_de(sit), "objeto": (p.objeto or "")[:160] or None,
            "valor": round(v, 2), "estagio": estagio,
            "valor_solicitado": round(float(getattr(p, "valor_proposta", 0) or getattr(p, "valor_indicado", 0) or 0), 2),
            "valor_aprovado": round(fed.valor_aprovado_efetivo(p), 2),
            "valor_empenhado": round(float(getattr(p, "valor_empenhado", 0) or 0), 2),
            "valor_pago": round(float(getattr(p, "valor_pago", 0) or 0), 2),
            "situacao_oficial": getattr(p, "situacao_original", None),
            "exercicio": getattr(p, "exercicio", None),
            "tipo_recurso": of["tipo_recurso"], "tipo_proposta": of["tipo_proposta"],
            "acao_orcamentaria": getattr(p, "acao_orcamentaria", None),
            "portaria_numero": getattr(p, "portaria_numero", None),
            "portaria_data": _iso(getattr(p, "portaria_data", None)),
            "numero_instrumento": getattr(p, "numero_instrumento", None) or None,
            "ultima_consulta_investsus": _iso(getattr(p, "ultima_consulta_investsus", None)),
            "fonte": getattr(p, "fonte_dado", None)}


def _pct(parte: float | None, total: float | None) -> float | None:
    if parte is None or not total:
        return None
    return round(parte / total * 100, 1)


def montar_painel(tetos: dict[str, dict], propostas: Iterable[Any], modalidade_de,
                  exercicio: int = EXERCICIO_PADRAO, limites_programas: dict[str, dict] | None = None) -> dict:
    """tetos: categoria → registro gravado (valor, situacao, documento...).
    propostas: PropostaInvestSUS do município (já filtradas por esfera federal).
    modalidade_de: função proposta → rp6 | rp7 | rp8 | programa | a_classificar."""
    consumo: dict[str, list[dict]] = {c: [] for c in ("individual_pap", "individual_mac",
                                                      "coletiva_pap", "coletiva_mac")}
    excluidas: dict[str, list[dict]] = {c: [] for c in consumo}
    a_classificar: dict[str, list[dict]] = {"individual": [], "coletiva": []}
    sem_modalidade: list[dict] = []
    programas: dict[str, dict] = {}
    outros_exercicios = 0

    for p in propostas:
        if p.exercicio != exercicio:
            outros_exercicios += 1
            continue
        mod = modalidade_de(p)
        grupo = _MOD_GRUPO.get(mod)
        linha = _linha(p, mod)
        if grupo == "programa":
            prog = getattr(p, "programa", None)
            chave = (getattr(prog, "nome", None) or p.bloco_financiamento or p.acao_orcamentaria
                     or p.objeto or "Programa não identificado")[:120]
            g = programas.setdefault(chave, {"programa": chave, "propostas": [], "excluidas": [],
                                             "valor_solicitado": 0.0, "valor_aprovado": 0.0, "valor_pago": 0.0})
            linha["classificacao"] = _classificacao_programa(p)
            linha["area"] = area_financiamento(linha["tipo_proposta"], p.acao_orcamentaria, p.componente,
                                               p.bloco_financiamento, chave, p.objeto)
            if linha["fase"] in _SITUACOES_SEM_CONSUMO:
                g["excluidas"].append(linha)
            else:
                g["propostas"].append(linha)
                g["valor_solicitado"] += linha["valor"]
                g["valor_aprovado"] += fed.valor_aprovado_efetivo(p)
                g["valor_pago"] += float(p.valor_pago or 0)
            continue
        comp = componente_do_teto(p)
        if comp == "nao_consome":
            continue
        if grupo is None:
            if comp in ("pap", "mac"):
                sem_modalidade.append({**linha, "componente": comp})
            continue
        if comp == "a_classificar":
            if linha["fase"] not in _SITUACOES_SEM_CONSUMO:
                a_classificar[grupo].append(linha)
            continue
        cat = f"{grupo}_{comp}"
        linha["componente"] = comp
        linha["classificacao"] = _CLASSIFICACAO[comp]
        (excluidas if linha["fase"] in _SITUACOES_SEM_CONSUMO else consumo)[cat].append(linha)

    cards = []
    for cat, linhas in consumo.items():
        fonte = fontes_do_exercicio(exercicio).get(cat)
        teto = tetos.get(cat) or {}
        teto_valor = teto.get("valor")
        comprometido = round(sum(x["valor"] for x in linhas), 2)
        saldo = round(teto_valor - comprometido, 2) if teto_valor is not None else None
        grupo = cat.split("_")[0]
        pend = a_classificar[grupo]
        if teto_valor is None:
            situacao = SITUACAO_NAO_DISPONIVEL
        elif teto.get("situacao") == SITUACAO_PENDENTE or pend:
            situacao = SITUACAO_PENDENTE
        else:
            situacao = SITUACAO_CONFIRMADO
        por_estagio: dict[str, float] = {}
        por_modalidade: dict[str, dict] = {}
        for x in linhas:
            por_estagio[x["estagio"]] = round(por_estagio.get(x["estagio"], 0) + x["valor"], 2)
            m = por_modalidade.setdefault(x["modalidade"], {"qtd": 0, "valor": 0.0})
            m["qtd"] += 1
            m["valor"] = round(m["valor"] + x["valor"], 2)
        memoria = [
            f"Teto oficial: {_brl(teto_valor)} — {teto.get('documento') or (fonte.documento if fonte else '—')}.",
            f"Regra do teto: {fonte.regra}" if fonte else "Regra do teto: não cadastrada para o exercício.",
            (f"Comprometido: {_brl(comprometido)} = soma de {len(linhas)} proposta(s) {exercicio} de custeio "
             f"Incremento Temporário {cat.split('_')[1].upper()} desta modalidade, um único estágio por proposta "
             "(aprovado; se não aprovado, valor da proposta; se não cadastrada, indicado). Empenhado e pago "
             "não são somados de novo."),
            (f"Saldo remanescente = {_brl(teto_valor)} − {_brl(comprometido)} = {_brl(saldo)}."
             if saldo is not None else "Saldo não calculado: teto oficial não disponível."),
        ]
        if excluidas[cat]:
            memoria.append(f"{len(excluidas[cat])} proposta(s) cancelada(s)/rejeitada(s) não subtraída(s) — "
                           "conferir no InvestSUS se o valor voltou ao teto.")
        if pend:
            memoria.append(f"{len(pend)} proposta(s) {grupo}(is) {exercicio} sem componente identificado "
                           "(PAP/MAC, custeio ou investimento) ficaram fora do cálculo — classificar para validar o saldo.")
        if teto.get("situacao") == SITUACAO_PENDENTE and (teto.get("detalhes") or {}).get("observacao"):
            memoria.append(teto["detalhes"]["observacao"])
        cards.append({
            "categoria": cat, "grupo": grupo, "componente": cat.split("_")[1],
            "rotulo": fonte.rotulo if fonte else cat,
            "teto": _teto_publico(teto, fonte),
            "comprometido": comprometido,
            "saldo": saldo,
            "acima_do_teto": saldo is not None and saldo < 0,
            "perc_utilizado": _pct(comprometido, teto_valor),
            "perc_disponivel": _pct(saldo, teto_valor) if saldo is not None else None,
            "situacao": situacao,
            "por_estagio": por_estagio,
            "por_modalidade": por_modalidade,
            "propostas": linhas,
            "excluidas": excluidas[cat],
            "memoria_calculo": memoria,
        })

    programacao = montar_programacao(programas, limites_programas or {}, exercicio)
    return {
        "exercicio": exercicio,
        "cards": cards,
        "resumo": resumo_gerencial(cards, programacao["programas"]),
        "a_classificar": a_classificar,
        "sem_modalidade": sem_modalidade,
        "propostas_outros_exercicios": outros_exercicios,
        "programacao": programacao,
        "fontes": [{"categoria": f.categoria, "rotulo": f.rotulo, "documento": f.documento,
                    "url_planilha": f.url_planilha, "url_pagina": f.url_pagina,
                    "data_publicacao": f.data_publicacao.isoformat()}
                   for f in fontes_do_exercicio(exercicio).values()],
    }


_CLASSIFICACAO = {"pap": "Custeio · Incremento Temporário PAP (ação 2E89)",
                  "mac": "Custeio · Incremento Temporário MAC (ação 2E90)"}

_RESUMO_ROTULO = {"individual": "Individuais — RP 6",
                  "coletiva": "Coletivas — RP 7 + RP 8 (teto único)"}


def chave_programa(nome: str) -> str:
    return fed._norm(nome or "")[:200]


def _classificacao_programa(p: Any) -> str:
    partes = ["Recurso de programa"]
    fin = getattr(p, "tipo_financiamento", None)
    if fin:
        partes.append(str(getattr(fin, "value", fin)).capitalize())
    acao = getattr(p, "acao_orcamentaria", None)
    if acao:
        partes.append(str(acao)[:60])
    return " · ".join(partes)


def montar_programacao(programas: dict[str, dict], limites: dict[str, dict], exercicio: int) -> dict:
    """Recursos de programa: teto = valor máximo autorizado registrado com referência oficial
    (portaria/edital ou tela do InvestSUS); utilizado = um estágio por proposta, sem canceladas
    e rejeitadas; saldo = teto − utilizado. Sem limite registrado, teto e saldo ficam
    "não disponível" — nunca estimados. Limites registrados sem proposta também aparecem."""
    por_chave = {chave_programa(k): v for k, v in limites.items()}
    usados: set[str] = set()
    saida = []
    for g in programas.values():
        ch = chave_programa(g["programa"])
        lim = por_chave.get(ch)
        if lim:
            usados.add(ch)
        saida.append(_card_programa(g, lim, exercicio))
    for ch, lim in por_chave.items():
        if ch not in usados:
            vazio = {"programa": lim.get("programa") or ch, "propostas": [], "excluidas": [],
                     "valor_solicitado": 0.0, "valor_aprovado": 0.0, "valor_pago": 0.0}
            saida.append(_card_programa(vazio, lim, exercicio))
    saida.sort(key=lambda g: (-(g["valor_solicitado"] or 0), g["programa"]))
    com_limite = sum(1 for g in saida if g["valor_maximo"] is not None)
    if saida and com_limite == len(saida):
        situacao = SITUACAO_CONFIRMADO
    elif com_limite:
        situacao = SITUACAO_PENDENTE
    else:
        situacao = SITUACAO_NAO_DISPONIVEL
    return {
        "situacao": situacao,
        "nota": ("Recursos de programação do Ministério da Saúde não têm teto municipal único publicado pelo "
                 f"FNS: o valor máximo autorizado é definido na portaria/edital de cada programa ({exercicio}) e "
                 "aparece no InvestSUS ao cadastrar a proposta. Registre o valor com a referência oficial para "
                 "calcular o saldo; sem registro, teto e saldo ficam como \"não disponível\"."),
        "programas": saida,
    }


def _area_do_grupo(g: dict) -> str:
    areas = {x.get("area") for x in g["propostas"] + g.get("excluidas", []) if x.get("area")}
    if len(areas) == 1:
        return areas.pop()
    if not areas:
        return area_financiamento(g["programa"])
    return "misto"


def _card_programa(g: dict, lim: dict | None, exercicio: int) -> dict:
    utilizado = round(sum(x["valor"] for x in g["propostas"]), 2)
    teto = lim.get("valor") if lim else None
    saldo = round(teto - utilizado, 2) if teto is not None else None
    memoria = [
        (f"Teto (valor máximo autorizado): {_brl(teto)} — {lim.get('documento')}."
         if lim else "Teto: valor máximo autorizado ainda não registrado (portaria/edital do programa não informado)."),
        (f"Utilizado: {_brl(utilizado)} = soma de {len(g['propostas'])} proposta(s) {exercicio} deste programa, "
         "um único estágio por proposta (aprovado; se não aprovado, valor da proposta; se não cadastrada, "
         "indicado). Empenhado e pago não são somados de novo."),
        (f"Saldo disponível = {_brl(teto)} − {_brl(utilizado)} = {_brl(saldo)}."
         if saldo is not None else "Saldo não calculado: valor máximo autorizado não registrado."),
    ]
    if g.get("excluidas"):
        memoria.append(f"{len(g['excluidas'])} proposta(s) cancelada(s)/rejeitada(s) não subtraída(s).")
    return {
        "programa": g["programa"],
        "area": _area_do_grupo(g),
        "propostas": g["propostas"], "excluidas": g.get("excluidas", []),
        "valor_solicitado": utilizado,
        "solicitado": round(sum(x.get("valor_solicitado", 0) for x in g["propostas"]), 2),
        "aprovado": round(sum(x.get("valor_aprovado", 0) for x in g["propostas"]), 2),
        "pago": round(sum(x.get("valor_pago", 0) for x in g["propostas"]), 2),
        "valor_aprovado": round(g["valor_aprovado"], 2), "valor_pago": round(g["valor_pago"], 2),
        "valor_maximo": teto, "saldo": saldo,
        "acima_do_teto": saldo is not None and saldo < 0,
        "perc_utilizado": _pct(utilizado, teto),
        "perc_disponivel": _pct(saldo, teto) if saldo is not None else None,
        "situacao_limite": SITUACAO_CONFIRMADO if lim else SITUACAO_NAO_DISPONIVEL,
        "limite": ({k: lim.get(k) for k in ("valor", "documento", "url", "observacao", "registrado_em",
                                            "registrado_por")} if lim else None),
        "memoria_calculo": memoria,
    }


def resumo_gerencial(cards: list[dict], programas: list[dict] | None = None) -> dict:
    """Quadro consolidado do município: uma linha por teto oficial (individual/coletiva × PAP/MAC).
    RP 7 e RP 8 dividem o mesmo teto, então aparecem numa linha só — nada é contado duas vezes.
    Totais só quando todos os tetos do quadro foram lidos (sem teto não há total oficial)."""
    linhas = []
    for c in cards:
        linhas.append({
            "categoria": c["categoria"], "grupo": c["grupo"], "componente": c["componente"],
            "modalidade": _RESUMO_ROTULO.get(c["grupo"], c["grupo"]),
            "modalidades": ["rp6"] if c["grupo"] == "individual" else ["rp7", "rp8"],
            "teto": c["teto"].get("valor"), "utilizado": c["comprometido"], "saldo": c["saldo"],
            "perc_utilizado": c["perc_utilizado"], "situacao": c["situacao"],
            "qtd_propostas": len(c["propostas"]),
            "por_modalidade": c["por_modalidade"],
        })
    completos = all(x["teto"] is not None for x in linhas) and bool(linhas)
    utilizado = round(sum(x["utilizado"] for x in linhas), 2)
    teto = round(sum(x["teto"] for x in linhas), 2) if completos else None
    total = {
        "teto": teto, "utilizado": utilizado,
        "saldo": round(teto - utilizado, 2) if teto is not None else None,
        "perc_utilizado": _pct(utilizado, teto),
        "completo": completos,
        "qtd_propostas": sum(x["qtd_propostas"] for x in linhas),
    }
    progs = [{"programa": g["programa"], "teto": g["valor_maximo"], "utilizado": g["valor_solicitado"],
              "saldo": g["saldo"], "perc_utilizado": g["perc_utilizado"], "situacao": g["situacao_limite"],
              "qtd_propostas": len(g["propostas"])} for g in (programas or [])]
    prog_completo = bool(progs) and all(x["teto"] is not None for x in progs)
    p_util = round(sum(x["utilizado"] for x in progs), 2)
    p_teto = round(sum(x["teto"] for x in progs), 2) if prog_completo else None
    total_programas = {"teto": p_teto, "utilizado": p_util,
                       "saldo": round(p_teto - p_util, 2) if p_teto is not None else None,
                       "perc_utilizado": _pct(p_util, p_teto), "completo": prog_completo,
                       "qtd_propostas": sum(x["qtd_propostas"] for x in progs)}
    return {"linhas": linhas, "total": total, "programas": progs, "total_programas": total_programas}


def _teto_publico(teto: dict, fonte: FonteTeto | None) -> dict:
    def iso(v):
        return v.isoformat() if isinstance(v, (date, datetime)) else v
    return {
        "valor": teto.get("valor"),
        "situacao": teto.get("situacao") or SITUACAO_NAO_DISPONIVEL,
        "documento": teto.get("documento") or (fonte.documento if fonte else None),
        "url_planilha": teto.get("url_planilha") or (fonte.url_planilha if fonte else None),
        "url_pagina": teto.get("url_pagina") or (fonte.url_pagina if fonte else None),
        "data_publicacao": iso(teto.get("data_publicacao")) or (fonte.data_publicacao.isoformat() if fonte else None),
        "consultado_em": iso(teto.get("consultado_em")),
        "arquivo_modificado_em": teto.get("arquivo_modificado_em"),
        "detalhes": teto.get("detalhes") or {},
        "erro": teto.get("erro") if teto else "Tetos ainda não consultados — use \"Atualizar Tetos Municipais\".",
    }


def _brl(v: float | None) -> str:
    if v is None:
        return "não disponível"
    s = f"{abs(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{'-' if v < 0 else ''}R$ {s}"
