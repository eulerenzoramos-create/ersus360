"""
InvestSUS — plano de trabalho (leitura do portal) e simulação ação × natureza. Sem acesso a banco.

O navegador da pessoa logada no gov.br consulta SÓ por GET (nada é gravado no InvestSUS) as mesmas
rotas que a tela "Cadastro de Proposta" usa, lidas do código público do portal e conferidas com a
proposta 63000829386202600 (login gov.br da gestora) em 01/12/2026:

    GET /indicacao-objeto/proposta/{coProposta}/cadastro
    GET /indicacao-objeto/plano-trabalho/{idPlanoTrabalho}                 plano já lançado
    GET /indicacao-objeto/natureza-despesa?idObjeto=&idTipoEmenda=         naturezas permitidas
    GET /indicacao-objeto/meta/pai?idTipoTeto=&cnpj=&cnesPrivado=&cnes=…   programas
    GET /indicacao-objeto/meta/filha?idMetaPai=…                           quadros → grupos → ações
    GET /indicacao-objeto/limite/limite-(cnes|ibge)-parcela-unica          limite a indicar do programa

Regras do portal (mesma fonte):
  - o valor do plano de programa é o valor da unidade; a soma das ações de CADA quadro e a soma das
    naturezas têm de ser iguais a ele (são duas listas separadas: o InvestSUS não cruza ação × natureza);
  - a natureza não se repete; ação pode ter valor mínimo e máximo;
  - ações fora da portaria (stPortaria = 0) não passam do percentual (vlPercentualPortaria) do plano;
  - em CUSTEIO MAC/PAP, a soma não passa do limite a indicar do programa;
  - programa e justificativa são obrigatórios.

O cruzamento ação × natureza existe só na simulação do ERSUS360.
"""
from __future__ import annotations

import re
from collections import defaultdict

from services import investsus_federal as fed
from services.investsus_detalhe import NATUREZAS, _num, _texto, normalizar_detalhe, somente_digitos

FONTE = "InvestSUS — Cadastro de Proposta (leitura pelo navegador logado no gov.br)"
QUADRO_PADRAO = "Ações e serviços"
MAX_LINHAS = 80
_RE_PESSOAL = re.compile(r"cpf|e-?mail|telefone|celular|senha|token|cookie|dirigente|responsavel|login|usuario|"
                         r"nascimento|endereco|logradouro|dsip", re.I)
_RE_CPF = re.compile(r"(?<!\d)(\d{3}\.\d{3}\.\d{3}-\d{2}|\d{11})(?!\d)")
_REGRAS = [
    "A soma das ações de cada quadro tem de ser igual ao valor do plano.",
    "A soma das naturezas de despesa também tem de ser igual ao valor do plano, e a natureza não se repete.",
    "Programa e justificativa são obrigatórios.",
    "O InvestSUS pede as ações e as naturezas em listas separadas; o cruzamento das duas existe só nesta simulação.",
]


def sem_dado_pessoal(v, nivel: int = 0):
    """Cópia sem campos pessoais e sem número com formato de CPF."""
    if nivel > 14:
        return None
    if isinstance(v, dict):
        return {k: sem_dado_pessoal(x, nivel + 1) for k, x in v.items() if not _RE_PESSOAL.search(str(k))}
    if isinstance(v, list):
        return [sem_dado_pessoal(x, nivel + 1) for x in v[:500]]
    if isinstance(v, str):
        return _RE_CPF.sub("***", v)[:6000]
    if isinstance(v, int) and not isinstance(v, bool) and len(str(abs(v))) == 11:
        return None
    return v


def _dic(v) -> dict:
    return v if isinstance(v, dict) else {}


def _lista(v) -> list[dict]:
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def _opc(v) -> float | None:
    return None if v in (None, "") else _num(v)


def _acao(m: dict, programa: str, quadro: str, grupo: str | None) -> dict | None:
    nome = _texto(m.get("descricao"))
    if m.get("id") in (None, 0, "0") or not nome:
        return None
    portaria = m.get("stPortaria")
    return {"id": str(m["id"]), "acao": nome[:300], "grupo": grupo, "quadro": quadro, "programa": programa,
            "minimo": _opc(m.get("vlMinimo")), "maximo": _opc(m.get("vlMaximo")),
            "fora_portaria": portaria is not None and str(portaria).lower() in ("0", "false"),
            "percentual_portaria": _opc(m.get("vlPercentualPortaria"))}


def _catalogo(catalogos) -> dict:
    naturezas: dict[str, dict] = {}
    acoes: dict[tuple, dict] = {}
    programas: dict[tuple, dict] = {}
    for c in _lista(catalogos):
        for n in _lista(c.get("naturezas")):
            cod = re.sub(r"\D", "", str(n.get("codigo") or n.get("id") or ""))
            if cod and cod != "0":
                naturezas[cod] = {"codigo": cod, "descricao": _texto(n.get("descricao")) or NATUREZAS.get(cod)}
        for pr in _lista(c.get("programas")):
            raiz = _dic(pr.get("programa"))
            nome = _texto(raiz.get("descricao"))
            if not nome or raiz.get("id") in (None, 0, "0"):
                continue
            quadros = [(_texto(_dic(q.get("quadro")).get("descricao")) or QUADRO_PADRAO, _lista(q.get("grupos")))
                       for q in _lista(pr.get("quadros"))]
            programas[str(raiz["id"]), str(c.get("cnes"))] = {
                "id": str(raiz["id"]), "programa": nome, "cnes": str(c.get("cnes") or "") or None,
                **{k: _opc(_dic(pr.get("limite")).get(v)) for k, v in
                   (("teto", "vlTeto"), ("utilizado", "vlUtilizado"), ("limite", "vlLimite"))},
                "quadros": list(dict.fromkeys(q for q, _ in quadros))}
            for qn, grupos in quadros:
                for g in grupos:
                    for m in _lista(g.get("acoes")):
                        a = _acao(m, nome, qn, _texto(_dic(g.get("grupo")).get("descricao")))
                        if a:
                            acoes[nome, qn, a["id"]] = a
    return {"naturezas": sorted(naturezas.values(), key=lambda n: n["codigo"]), "acoes": list(acoes.values()),
            "programas": list(programas.values())}


def normalizar_leitura(p: dict, cnpj_fundo: str) -> dict:
    """{numero, cadastro, planos, anexos, catalogos: [{cnes, naturezas, programas: [{programa, limite,
    quadros: [{quadro, grupos: [{grupo, acoes}]}]}]}], falhas} → conteúdo da leitura.
    ValueError quando não é a proposta/Fundo esperado."""
    cad = _dic(p.get("cadastro"))
    proj = _dic(cad.get("projeto"))
    if not proj:
        raise ValueError("O InvestSUS não devolveu o cadastro da proposta.")
    cnpj = somente_digitos(proj.get("cnpjFundo") or proj.get("cnpjEntidade"))
    if cnpj != somente_digitos(cnpj_fundo):
        raise ValueError("A proposta lida é de outro Fundo de Saúde.")
    if str(proj.get("nuSubprojeto") or "").strip() != str(p.get("numero") or "").strip():
        raise ValueError("A proposta lida no InvestSUS tem outro número.")
    det = normalizar_detalhe({"numero": p.get("numero"), "cadastro": cad, "planos": _lista(p.get("planos"))}, cnpj_fundo)
    obj, ent = _dic(cad.get("objeto")), _dic(cad.get("entidade"))
    falhas = [str(x)[:200] for x in p["falhas"][:40]] if isinstance(p.get("falhas"), list) else []
    return sem_dado_pessoal({
        "fonte": FONTE, "numero": det["numero"], "valor": round(_num(proj.get("vlProposta")), 2),
        "situacao": _texto(_dic(cad.get("situacao")).get("descricao")), "situacao_interna": _texto(proj.get("stInterna")),
        "tipo": _texto(proj.get("coTipoProjeto")),
        "secoes": {
            "entidade": {"nome": _texto(ent.get("nome") or ent.get("nomeEntidade") or proj.get("noEntidade")),
                         "cnpj": cnpj, "uf": _texto(proj.get("sgUf"))},
            "objeto": {"objeto": _texto(obj.get("descricaoObjeto")), "componente": _texto(obj.get("descricaoComponente")),
                       "programa": _texto(obj.get("descricaoProgramaEstrategico")),
                       "grupo_despesa": _texto(obj.get("descricaoGnd")),
                       "acao_orcamentaria": det["proposta"].get("acao_orcamentaria"),
                       "programa_trabalho": _texto(proj.get("dsProgramaTrabalho"))},
            "pas": {k.replace("digisus_", ""): v for k, v in det["digisus"].items()},
            "unidades": [{"cnes": u["cnes"], "nome": u["nome"], "valor": u["valor"],
                          "tem_plano": bool(u["id_plano"])} for u in det["unidades"]],
            "anexos": [{"documento": (_texto(a.get("documento")) or "Anexo")[:300],
                        "tipo": _texto(a.get("descricaoDocumento"))} for a in _lista(p.get("anexos"))],
            "cib_anexada": bool(proj.get("arquivoCib")),
        },
        "plano_lancado": [{"cnes": pl["cnes"], "valor": pl["valor"], "justificativa": pl["justificativa"],
                           "acoes": [{"acao": m["descricao"], "caminho": m["caminho"], "valor": m["valor"]} for m in pl["metas"]],
                           "naturezas": pl["naturezas"]} for pl in det["planos"]],
        "catalogo": _catalogo(p.get("catalogos")),
        "regras": _REGRAS, "falhas": falhas,
    })


# ── Simulação ──────────────────────────────────────────────────────────────────

# "oficial" só o servidor atribui, conferindo o id no catálogo lido
ORIGENS = {"oficial": "Ação do catálogo oficial do InvestSUS", "historico": "Plano ou gasto anterior do município",
           "elaboracao": "Aba Ações da proposta com IA", "municipio": "Digitada pelo município"}


def cent(v) -> int:
    return round(float(v) * 100)


def brl(v: float) -> str:
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def naturezas_disponiveis(leitura: dict | None, financiamento: str | None) -> dict:
    """As oficiais, quando já lidas; senão a lista de referência do ERSUS360, dita como tal."""
    ofic = _dic(_dic(leitura).get("catalogo")).get("naturezas") or []
    if ofic:
        return {"oficial": True, "itens": ofic}
    grupo = {"investimento": "44", "custeio": "33"}.get(financiamento or "", "")
    return {"oficial": False, "itens": [{"codigo": k, "descricao": v} for k, v in NATUREZAS.items() if k.startswith(grupo)]}


def oficiais_por_id(leitura: dict | None) -> dict[str, dict]:
    return {a["id"]: a for a in _dic(_dic(leitura).get("catalogo")).get("acoes") or []}


def quadro_de(nome, oficiais: dict[str, dict]) -> str:
    """Quadro da ação fora do catálogo. Com catálogo lido, só existem os quadros dele: um quadro
    a mais abriria espaço para a soma passar do valor da proposta."""
    nome = str(nome or "").strip()[:200]
    quadros = list(dict.fromkeys(a["quadro"] for a in oficiais.values()))
    if not quadros:
        return nome or QUADRO_PADRAO
    return next((q for q in quadros if fed._norm(q) == fed._norm(nome)), quadros[0])


def normalizar_linhas(linhas, naturezas: set[str], total: float, oficiais: dict[str, dict]) -> list[dict]:
    """Confere o que veio da tela. Valor negativo, natureza desconhecida ou soma acima do total: ValueError."""
    if not isinstance(linhas, list) or len(linhas) > MAX_LINHAS:
        raise ValueError(f"Envie até {MAX_LINHAS} ações.")
    out, soma, vistos = [], defaultdict(int), set()
    for i, x in enumerate(linhas, 1):
        bruto = x.get("valores") if isinstance(x, dict) else None
        if not isinstance(bruto, dict):
            raise ValueError(f"Linha {i} inválida.")
        ref = oficiais.get(str(x.get("id_oficial") or ""))
        nome = ref["acao"] if ref else str(x.get("acao") or "").strip()[:300]
        if not nome:
            raise ValueError(f"Linha {i}: informe a ação.")
        quadro = ref["quadro"] if ref else quadro_de(x.get("quadro"), oficiais)
        grupo = ref["grupo"] if ref else str(x.get("grupo") or "").strip()[:300] or None
        # o portal repete nome com id diferente (ex.: 3218 e 3221): ação oficial se distingue pelo id
        chave = ref["id"] if ref else (fed._norm(quadro), fed._norm(grupo), fed._norm(nome))
        if chave in vistos:
            raise ValueError(f"A ação “{nome}” está repetida.")
        vistos.add(chave)
        origem = "oficial" if ref else x.get("origem") if x.get("origem") in ("historico", "elaboracao") else "municipio"
        valores = {}
        for nat, v in bruto.items():
            try:
                c = cent(v or 0)
            except (TypeError, ValueError, OverflowError) as e:
                raise ValueError(f"{nome}: valor inválido.") from e
            if not 0 <= c <= 10 ** 13:
                raise ValueError(f"{nome}: valor inválido.")
            if c == 0:
                continue
            if nat not in naturezas:
                raise ValueError(f"{nome}: a natureza {str(nat)[:12]} não está na lista.")
            valores[nat] = c / 100
            soma[quadro] += c
        out.append({"id_oficial": ref["id"] if ref else None, "acao": nome, "grupo": grupo, "quadro": quadro,
                    "origem": origem, "valores": valores})
    for q, c in soma.items():
        if c > cent(total):
            raise ValueError(f"A soma de “{q}” ({brl(c / 100)}) passa do valor da proposta ({brl(total)}).")
    return out


def resumir(linhas: list[dict], total: float, leitura: dict | None, naturezas_ok: set[str]) -> dict:
    """Totais e avisos das regras do InvestSUS. Não altera a simulação."""
    quadros: dict[str, dict] = {}
    for x in linhas:
        q = quadros.setdefault(x["quadro"], {"soma": 0, "naturezas": defaultdict(int)})
        for n, v in x["valores"].items():
            q["soma"] += cent(v)
            q["naturezas"][n] += cent(v)
    usados = {k: q for k, q in quadros.items() if q["soma"]}
    avisos: list[str] = []
    por_id = oficiais_por_id(leitura)
    programas: set[str] = set()
    fora: dict[str, int] = defaultdict(int)
    perc: dict[str, list[float]] = defaultdict(list)
    for x in linhas:
        v = sum(cent(z) for z in x["valores"].values())
        if not v:
            continue
        a = por_id.get(x["id_oficial"] or "")
        if not a:
            if por_id:
                avisos.append(f"“{x['acao']}” não está no catálogo oficial lido.")
            continue
        programas.add(a["programa"])
        if a["minimo"] and v < cent(a["minimo"]):
            avisos.append(f"“{x['acao']}”: abaixo do mínimo oficial de {brl(a['minimo'])}.")
        if a["maximo"] and v > cent(a["maximo"]):
            avisos.append(f"“{x['acao']}”: acima do máximo oficial de {brl(a['maximo'])}.")
        if a["fora_portaria"] and a["percentual_portaria"] is not None:
            fora[x["quadro"]] += v
            perc[x["quadro"]].append(a["percentual_portaria"])
    if len(programas) > 1:
        avisos.append("O plano do InvestSUS aceita um programa só, e há ações de mais de um: " + "; ".join(sorted(programas)) + ".")
    for q, v in fora.items():
        lim = round(cent(total) * sum(perc[q]) / len(perc[q]) / 100)
        if v > lim:
            avisos.append(f"{q}: as ações fora da portaria somam {brl(v / 100)}; o limite é {brl(lim / 100)}.")
    for pr in _dic(_dic(leitura).get("catalogo")).get("programas") or []:
        if pr["programa"] not in programas:
            continue
        for q in pr["quadros"]:
            if q not in usados:
                avisos.append(f"O quadro “{q}” do programa ainda está sem valor.")
            elif pr["limite"] is not None and usados[q]["soma"] > cent(pr["limite"]):
                avisos.append(f"{q}: acima do limite a indicar do programa ({brl(pr['limite'])}).")
    if len({tuple(sorted(q["naturezas"].items())) for q in usados.values()}) > 1:
        avisos.append("As naturezas têm valores diferentes entre os quadros; no InvestSUS a lista de naturezas é uma só.")
    for n in sorted({n for q in usados.values() for n in q["naturezas"]} - naturezas_ok):
        avisos.append(f"A natureza {n} não está na lista de naturezas da proposta.")
    return {"total": total,
            "quadros": [{"quadro": k, "soma": q["soma"] / 100, "saldo": (cent(total) - q["soma"]) / 100,
                         "naturezas": {n: v / 100 for n, v in sorted(q["naturezas"].items())}} for k, q in quadros.items()],
            "fechada": bool(usados) and all(q["soma"] == cent(total) for q in usados.values()),
            "avisos": list(dict.fromkeys(avisos))}


def ratear(linhas: list[dict], total: float) -> list[dict]:
    """Distribui o total na proporção dos pesos, fechando no centavo (maiores restos)."""
    celulas = [(i, n, p) for i, x in enumerate(linhas) for n, p in x["pesos"].items() if p > 0]
    base, alvo = sum(p for _, _, p in celulas), cent(total)
    if base <= 0 or alvo <= 0:
        return []
    exato = [p * alvo / base for _, _, p in celulas]
    c = [int(e) for e in exato]
    for k in sorted(range(len(c)), key=lambda k: exato[k] - c[k], reverse=True)[:alvo - sum(c)]:
        c[k] += 1
    out = [{**{k: v for k, v in x.items() if k != "pesos"}, "valores": {}} for x in linhas]
    for (i, n, _), v in zip(celulas, c):
        if v:
            out[i]["valores"][n] = v / 100
    return [x for x in out if x["valores"]]


def casar_oficial(linhas: list[dict], leitura: dict | None, programa: str | None = None) -> list[dict]:
    """Liga a ação ao catálogo oficial só quando o nome é igual e único (sem aproximação). O mesmo nome existe
    em mais de um programa: com o programa escolhido, só ele conta; o grupo desempata."""
    por_nome: dict[str, dict[str, dict]] = defaultdict(dict)
    oficiais = oficiais_por_id(leitura)
    for a in oficiais.values():
        if programa and a["programa"] != programa:
            continue
        por_nome[fed._norm(a["acao"])][a["id"]] = a
    out = []
    for x in linhas:
        achados = list(por_nome.get(fed._norm(x["acao"]), {}).values())
        if len(achados) > 1:
            achados = [a for a in achados if fed._norm(a["grupo"]) == fed._norm(x["grupo"])]
        if len(achados) == 1:
            a = achados[0]
            x = {**x, "id_oficial": a["id"], "acao": a["acao"], "grupo": a["grupo"], "quadro": a["quadro"], "origem": "oficial"}
        else:
            x = {**x, "quadro": quadro_de(x["quadro"], oficiais)}
        out.append(x)
    return out


def restringir_ao_programa(linhas: list[dict], leitura: dict | None, programa: str, total: float) -> dict:
    """Deixa na estimativa só ações do catálogo do programa escolhido e redistribui o total entre elas na mesma
    proporção. Ações fora da portaria ficam no limite do portal (percentual do plano); o excedente vai para as demais.
    → {linhas, fora_do_programa: [{acao, valor}], ajuste: texto | None, sem_destino: R$ que não coube}."""
    of = oficiais_por_id(leitura)
    dentro = [x for x in linhas if of.get(x.get("id_oficial") or "", {}).get("programa") == programa]
    fora_prog = [{"acao": x["acao"], "valor": sum(cent(v) for v in x["valores"].values()) / 100}
                 for x in linhas if x not in dentro]
    alvo = cent(total)
    excecao = [x for x in dentro if of[x["id_oficial"]]["fora_portaria"] and of[x["id_oficial"]]["percentual_portaria"] is not None]
    normais = [x for x in dentro if x not in excecao]
    peso = lambda xs: sum(cent(v) for x in xs for v in x["valores"].values())
    we, wn = peso(excecao), peso(normais)
    ajuste = None
    if we + wn == 0:
        return {"linhas": [], "fora_do_programa": fora_prog, "ajuste": None, "sem_destino": total}
    para_excecao = alvo if not wn else round(alvo * we / (we + wn))
    if excecao:
        pct = sum(of[x["id_oficial"]]["percentual_portaria"] for x in excecao) / len(excecao)
        teto = round(alvo * pct / 100)
        if para_excecao > teto:
            ajuste = (f"As ações fora da portaria ficariam com {brl(para_excecao / 100)}; foram limitadas a {brl(teto / 100)} "
                      f"({pct:g}% do plano)" + (", e a diferença foi para as demais ações na mesma proporção." if wn else "."))
            para_excecao = teto
    para_normais = alvo - para_excecao if wn else 0
    rateio = lambda xs, c: ratear([{**x, "pesos": x["valores"]} for x in xs], c / 100) if c > 0 else []
    novas = rateio(excecao, para_excecao) + rateio(normais, para_normais)
    return {"linhas": novas, "fora_do_programa": fora_prog, "ajuste": ajuste,
            "sem_destino": (alvo - para_excecao - para_normais) / 100}
