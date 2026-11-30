"""
Opções de execução das ações da proposta (aba Ações): o técnico marca a ação e escolhe como ela será executada;
daqui saem as linhas do plano de aplicação, as metas quantitativas e os cronogramas. Nada é calculado pela IA.

O catálogo é só de opções para marcar: cada uma aponta a finalidade da norma em que cabe. Ação fora do catálogo entra
como "Outra ação". Quantidade, prazo e valor são sempre do município.
"""
from __future__ import annotations

import re
from collections import defaultdict

from services import propostas_normas as P
from services.investsus_detalhe import NATUREZAS

# (código, rótulo, finalidade da norma em que cabe)
_MAC = [
    ("oci", "Ofertas de cuidado integrado (consultas e exames especializados)", "10_I"),
    ("consulta_esp", "Consultas especializadas", "10_I"),
    ("exame_esp", "Exames e diagnósticos especializados", "10_I"),
    ("cirurgia_eletiva", "Cirurgias eletivas", "10_II"),
    ("prenatal_alto_risco", "Pré-natal de alto risco e exames da gestante", "10_III"),
    ("parto_nascimento", "Assistência ao parto, nascimento e recém-nascido", "10_III"),
    ("rastreio_cancer", "Rastreamento e diagnóstico de câncer", "10_IV"),
    ("servico_habilitavel", "Serviço especializado a habilitar ou qualificar", "10_V"),
    ("manutencao_hospital", "Manutenção do hospital e dos serviços especializados próprios", "outras"),
    ("urgencia", "Atendimento de urgência e emergência", "outras"),
    ("internacao", "Internações clínicas", "outras"),
    ("laboratorio", "Apoio laboratorial e de imagem da rede própria", "outras"),
    ("tfd", "Deslocamento de usuários para atendimento especializado", "outras"),
]
_PAP = [
    ("equipes", "Fortalecimento ou credenciamento de equipes e serviços da APS", "8_I"),
    ("vacinacao", "Busca ativa e vacinação", "8_II"),
    ("transmissiveis", "Controle de doenças transmissíveis", "8_II"),
    ("cronicas", "Rastreamento e controle de condições crônicas", "8_III"),
    ("deslocamento_aps", "Deslocamento de usuários com condição crônica", "8_III"),
    ("navegacao", "Navegação do cuidado", "8_IV"),
    ("mulher", "Atenção integral à saúde da mulher", "8_V"),
    ("idoso", "Cuidado à pessoa idosa", "8_VI"),
    ("fluvial", "Atendimento de equipes em área de acesso fluvial", "8_VII"),
    ("quilombola", "Atendimento a comunidades quilombolas", "8_VII"),
    ("manutencao_ubs", "Manutenção das unidades básicas", "outras"),
    ("insumos_aps", "Insumos e materiais da APS", "outras"),
]
_RP6_MAC = [
    ("manutencao_publica", "Manutenção das unidades públicas especializadas", "27_I"),
    ("contratualizacao", "Contratualização com entidade sem fins lucrativos", "27_II"),
    ("expansao_mac", "Expansão e qualificação da média e alta complexidade", "27_III"),
    ("agora_tem", "Ações do Agora Tem Especialistas", "27_IV"),
]
_POR_REGRA = {"suplementar_mac": _MAC, "suplementar_pap": _PAP, "rp6_mac": _RP6_MAC}

# (código, rótulo, dispositivo conferido por regra)
_FORMAS: list[tuple[str, str, dict]] = [
    ("direta", "Execução direta pela Secretaria", {}),
    ("prestador", "Prestador contratualizado com o SUS", {"suplementar_mac": "P10169_12", "rp6_mac": "P10297_27"}),
    ("consorcio", "Consórcio público de saúde", {"rp6_mac": "P10297_27"}),
    ("mutirao", "Mutirão", {}),
    ("itinerante", "Equipe itinerante ou fluvial", {}),
    ("pactuada", "Referência pactuada com outro município ou Estado", {}),
    ("outra", "Outra forma (descrever)", {}),
]
UNIDADES = ["atendimentos", "consultas", "exames", "procedimentos", "cirurgias", "internações", "partos",
            "pessoas atendidas", "viagens", "visitas", "doses", "meses de manutenção"]
PERIODICIDADES = {"mes": "por mês", "total": "no total"}
DESEMBOLSOS = {"mensal": "Parcelas mensais iguais", "producao": "Conforme a produção comprovada", "unica": "Parcela única"}
_RE_MES = re.compile(r"^20\d{2}-(0[1-9]|1[0-2])$")


def _grupo_despesa(r: dict) -> str:
    return {"investimento": "44", "custeio": "33"}.get(r.get("natureza") or "", "")


def opcoes(chave_regra: str) -> dict:
    """Listas para marcar, já filtradas pela regra da proposta."""
    r = P.regra(chave_regra)
    fins = {k for k, _, _ in r["finalidades"]}
    return {
        "acoes": [{"codigo": c, "rotulo": t, "finalidade": f} for c, t, f in _POR_REGRA.get(chave_regra, []) if f in fins],
        "formas": [{"codigo": c, "rotulo": t, "norma": P.citar(d[chave_regra]) if chave_regra in d else None}
                   for c, t, d in _FORMAS],
        "unidades": UNIDADES,
        "periodicidades": [{"codigo": k, "rotulo": v} for k, v in PERIODICIDADES.items()],
        "desembolsos": [{"codigo": k, "rotulo": v} for k, v in DESEMBOLSOS.items()],
        "naturezas": [{"codigo": k, "rotulo": v.capitalize()} for k, v in NATUREZAS.items()
                      if k.startswith(_grupo_despesa(r))],
    }


def _txt(v, n: int) -> str:
    return str(v or "").strip()[:n]


def normalizar(itens: list, chave_regra: str, cnes_validos: set[str], metas_pms: set[str], acoes_pas: set[str]) -> list[dict]:
    """Confere o que veio da tela. Opção fora da lista é erro (ValueError), nunca aceita em silêncio."""
    if len(itens) > 40:
        raise ValueError("Envie até 40 ações.")
    fins = {k for k, _, _ in P.regra(chave_regra)["finalidades"]}
    op = opcoes(chave_regra)
    cat = {a["codigo"]: a for a in op["acoes"]}
    formas = {f["codigo"] for f in op["formas"]}
    naturezas = {n["codigo"] for n in op["naturezas"]}
    out, ids = [], set()
    for i, x in enumerate(itens, 1):
        ident = _txt(x.get("id"), 40) or f"a{i}"
        if ident in ids:
            raise ValueError(f"Ação {i} repetida.")
        ids.add(ident)
        cod = _txt(x.get("acao"), 60) or "outra"
        if cod.startswith("pas:"):
            if cod[4:] not in acoes_pas:
                raise ValueError(f"Ação {i}: ação da PAS não encontrada.")
        elif cod != "outra" and cod not in cat:
            raise ValueError(f"Ação {i}: opção desconhecida.")
        fin = x.get("finalidade") or (cat[cod]["finalidade"] if cod in cat else None)
        if fin is not None and fin not in fins:
            raise ValueError(f"Ação {i}: finalidade não existe nesta norma.")
        if x.get("forma") and x["forma"] not in formas:
            raise ValueError(f"Ação {i}: forma de execução inválida.")
        if x.get("periodicidade") and x["periodicidade"] not in PERIODICIDADES:
            raise ValueError(f"Ação {i}: periodicidade inválida.")
        if x.get("desembolso") and x["desembolso"] not in DESEMBOLSOS:
            raise ValueError(f"Ação {i}: forma de desembolso inválida.")
        if x.get("unidade") and x["unidade"] not in UNIDADES:
            raise ValueError(f"Ação {i}: unidade de medida inválida.")
        if x.get("inicio") and not _RE_MES.match(str(x["inicio"])):
            raise ValueError(f"Ação {i}: mês de início inválido.")
        if x.get("meta_pms") and x["meta_pms"] not in metas_pms:
            raise ValueError(f"Ação {i}: meta do PMS não encontrada.")
        try:
            cnes = list(dict.fromkeys(str(c) for c in x.get("cnes") or []))
            qtd = None if x.get("quantidade") in (None, "") else float(x["quantidade"])
            meses = None if x.get("meses") in (None, "") else int(x["meses"])
            desp = [{"natureza": _txt(z.get("natureza"), 10), "valor": round(float(z.get("valor") or 0), 2)}
                    for z in (x.get("despesas") or [])[:20]]
        except (TypeError, ValueError, AttributeError) as e:
            raise ValueError(f"Ação {i}: número inválido.") from e
        if any(c not in cnes_validos for c in cnes):
            raise ValueError(f"Ação {i}: CNES não encontrado entre os que atendem SUS.")
        if (qtd is not None and not 0 < qtd < 1e9) or (meses is not None and not 1 <= meses <= 60):
            raise ValueError(f"Ação {i}: quantidade ou prazo inválido.")
        if any(not 0 <= z["valor"] < 1e11 or z["natureza"] not in naturezas for z in desp):
            raise ValueError(f"Ação {i}: natureza de despesa não permitida nesta norma ou valor inválido.")
        out.append({"id": ident, "acao": cod, "descricao": _txt(x.get("descricao"), 400), "finalidade": fin,
                    "forma": x.get("forma") or None, "forma_descricao": _txt(x.get("forma_descricao"), 300), "cnes": cnes,
                    "quantidade": qtd, "unidade": x.get("unidade") or None,
                    "periodicidade": x.get("periodicidade") or "total", "inicio": x.get("inicio") or None, "meses": meses,
                    "meta_pms": x.get("meta_pms") or None, "desembolso": x.get("desembolso") or None, "despesas": desp})
    return out


# ── Leitura de uma ação ────────────────────────────────────────────────────────

def rotulo(a: dict, chave_regra: str, acoes_pas: dict | None = None) -> str:
    if a["acao"].startswith("pas:"):
        ref = (acoes_pas or {}).get(a["acao"][4:])
        base = ref["descricao"] if ref else a.get("rotulo_pas") or f"Ação da PAS {a['acao'][4:]}"
    else:
        base = next((t for c, t, _ in _POR_REGRA.get(chave_regra, []) if c == a["acao"]), "")
    if not base:
        return a.get("descricao") or ""
    return f"{base}: {a['descricao']}" if a.get("descricao") else base


def forma(a: dict) -> str:
    if a.get("forma") == "outra":
        return a.get("forma_descricao") or ""
    t = next((t for c, t, _ in _FORMAS if c == a.get("forma")), "")
    return f"{t} ({a['forma_descricao']})" if t and a.get("forma_descricao") else t


def total_quantidade(a: dict) -> float | None:
    q = a.get("quantidade")
    if q is None:
        return None
    if a.get("periodicidade") == "mes":
        return q * a["meses"] if a.get("meses") else None
    return q


def valor(a: dict) -> float:
    return round(sum(z["valor"] for z in a.get("despesas") or []), 2)


def numero(v: float) -> str:
    s = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return s[:-3] if s.endswith(",00") else s


def brl(v: float) -> str:
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def periodo(a: dict) -> str:
    if not a.get("inicio") or not a.get("meses"):
        return ""
    ano, mes = map(int, a["inicio"].split("-"))
    fim = ano * 12 + mes - 1 + a["meses"] - 1
    return f"{mes:02d}/{ano} a {fim % 12 + 1:02d}/{fim // 12} ({a['meses']} {'mês' if a['meses'] == 1 else 'meses'})"


def faltas(a: dict, chave_regra: str, tem_finalidades: bool) -> list[str]:
    f = []
    if not rotulo(a, chave_regra):
        f.append("descrição")
    if tem_finalidades and not a.get("finalidade"):
        f.append("finalidade")
    if not forma(a):
        f.append("forma de execução")
    if not a.get("cnes"):
        f.append("local (CNES)")
    if a.get("quantidade") is None or not a.get("unidade"):
        f.append("quantidade e unidade")
    if not a.get("inicio") or not a.get("meses"):
        f.append("início e prazo")
    if valor(a) <= 0:
        f.append("despesa")
    elif not a.get("desembolso"):
        f.append("desembolso")
    return f


# ── O que sai das ações ────────────────────────────────────────────────────────

def plano(acoes: list[dict]) -> list[dict]:
    """Linhas do plano de aplicação: uma por natureza × finalidade, somando as ações."""
    soma: dict[tuple, float] = defaultdict(float)
    for a in acoes:
        for z in a.get("despesas") or []:
            if z["valor"] > 0:
                soma[(z["natureza"], a.get("finalidade"))] += z["valor"]
    return [{"natureza": n, "descricao": NATUREZAS.get(n, "").capitalize(), "finalidade": f, "valor": round(v, 2),
             "fonte": "Ações"} for (n, f), v in soma.items()]


def resumo_plano(linhas: list[dict]) -> dict:
    """{(natureza, finalidade): valor} para comparar o plano gravado com as ações."""
    out: dict = {}
    for x in linhas:
        k = (re.sub(r"\D", "", str(x.get("natureza") or "")), x.get("finalidade"))
        out[k] = round(out.get(k, 0) + float(x.get("valor") or 0), 2)
    return out


def metas(acoes: list[dict], chave_regra: str, acoes_pas: dict, metas_pms: dict) -> list[dict]:
    out = []
    for a in acoes:
        t = rotulo(a, chave_regra, acoes_pas)
        ref = metas_pms.get(a.get("meta_pms") or "")
        detalhe = "; ".join(x for x in (forma(a), periodo(a)) if x)
        out.append({
            "tipo": "quantitativa", "descricao": t, "indicador": f"Número de {a['unidade']}" if a.get("unidade") else "",
            "forma_apuracao": "", "acoes": t + (f" ({detalhe})" if detalhe else ""), "quantidade": total_quantidade(a),
            "unidade": a.get("unidade"), "linha_base": None, "codigo_meta_pms": ref["codigo"] if ref else None,
            "fonte": "Definido pelo município" + (f"; contribui para a meta {ref['codigo']} do PMS" if ref else ""),
            "origem": "pessoa", "avisos": [], "acao_id": a["id"]})
    return out


def cronogramas(acoes: list[dict], chave_regra: str, acoes_pas: dict) -> dict[str, str]:
    if not acoes:
        return {}
    ex, fi = [], []
    for i, a in enumerate(acoes, 1):
        t = rotulo(a, chave_regra, acoes_pas) or "[INFORMAR: descrição da ação]"
        q = total_quantidade(a)
        ex.append(f"{i}. {t} — {periodo(a) or '[INFORMAR: início e prazo]'}; {forma(a) or '[INFORMAR: forma de execução]'}; "
                  + (f"{numero(q)} {a['unidade']}" if q and a.get("unidade") else "[INFORMAR: quantidade]")
                  + (f"; CNES {', '.join(a['cnes'])}" if a.get("cnes") else "") + ".")
        v = valor(a)
        modo = a.get("desembolso")
        if modo == "mensal" and v and a.get("meses"):
            parcela = round(v / a["meses"], 2)
            ultima = round(v - parcela * (a["meses"] - 1), 2)
            txt = f"{a['meses']} parcela(s) de {brl(parcela)}"
            if abs(ultima - parcela) > 0.004:
                txt += f" (a última de {brl(ultima)})"
        else:
            txt = DESEMBOLSOS[modo].lower() if modo else "[INFORMAR: forma de desembolso]"
        per = periodo(a)
        fi.append(f"{i}. {t} — {brl(v) if v else '[INFORMAR: valor]'}; {txt}{'; ' + per if per else ''}.")
    fi.append(f"Total das ações: {brl(sum(valor(a) for a in acoes))}.")
    return {"cronograma_execucao": "\n".join(ex), "cronograma_financeiro": "\n".join(fi)}


def para_ia(acoes: list[dict], chave_regra: str, acoes_pas: dict) -> list[dict]:
    """O que o município já definiu, no formato enviado à IA."""
    fins = {k: t for k, t, _ in P.regra(chave_regra)["finalidades"]}
    return [{"acao": rotulo(a, chave_regra, acoes_pas), "finalidade": fins.get(a.get("finalidade") or ""),
             "forma_de_execucao": forma(a) or None, "cnes": a.get("cnes"), "quantidade": a.get("quantidade"),
             "unidade": a.get("unidade"), "periodicidade": PERIODICIDADES.get(a.get("periodicidade") or ""),
             "quantidade_total": total_quantidade(a), "periodo": periodo(a) or None, "meses": a.get("meses"),
             "valor": valor(a) or None,
             "despesas": [{**z, "descricao": NATUREZAS.get(z["natureza"])} for z in a.get("despesas") or []]} for a in acoes]
