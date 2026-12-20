"""
Radar APS — painel financeiro do município e por equipe (área restrita, sempre o município da sessão).

Nenhuma regra de valor nasce aqui: pago, regra aplicada e tabela por classificação vêm do Simulador da APS, que confere
os parâmetros das portarias contra o pagamento publicado no e-Gestor. Quatro coisas ficam sempre separadas:
  pago (e-Gestor) × projetado (avaliação mais recente) × efeito da regra de transição × suspensões e descontos.
Pago é o efetivo repasse calculado pelo e-Gestor; o crédito em conta é conferido no FNS, em outra tela.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.egestor_pagamento import EgestorPagamentoConsolidado
from services import aps_simulador as sim
from services import cnes_validacao
from services.egestor_pagamento import _parcela_rotulo

COMP = {"vinculo": "Vínculo e acompanhamento", "qualidade": "Qualidade", "fixo": "Componente fixo", "custeio": "Custeio",
        "atendimento_remoto": "Atendimento remoto"}
COMPONENTES_POR_TIPO = {"eSF": 2, "eSFR": 2, "eSB": 1, "eMulti": 1}
SEM_DETALHE = ("eAP", "eCR", "eAPP")          # o Simulador ainda não separa o valor destas equipes


def _r(v: float) -> float:
    return round(v, 2)


def _base(l: dict, linhas: list[dict]) -> tuple[float | None, bool]:
    """(parte que não depende de classificação, estimada?). Equipe sem pagamento usa o valor igual pago às outras do tipo."""
    soma = [v for k, v in l["norma"].items() if k not in ("vinculo", "qualidade")]
    if soma:
        return _r(sum(soma)), False
    iguais = {_r(sum(v for k, v in x["atual"].items() if k not in ("vinculo", "qualidade")))
              for x in linhas if x["tipo"] == l["tipo"] and x["pagamento_ok"] and x["atual"]}
    return (iguais.pop(), True) if len(iguais) == 1 else (None, False)


def equipe(l: dict, linhas: list[dict]) -> dict:
    """Valores mensais de uma equipe. Só soma quando todas as partes são conhecidas."""
    n = COMPONENTES_POR_TIPO.get(l["tipo"])
    base, estimada = _base(l, linhas)
    tab = l["tabela"]
    completo = n is not None and base is not None and len(tab) == n and all(v is not None for t in tab.values() for v in t.values())
    classes = {k: (l[k] or {}).get("classificacao") for k in tab}
    pago = l["atual_total"] if l["pagamento_ok"] else None
    real = maximo = previsto = None
    if completo:
        maximo = _r(base + sum(t["otimo"] for t in tab.values()))
        if len([k for k in tab if l["norma"].get(k) is not None]) == n:
            previsto = _r(base + sum(l["norma"][k] for k in tab))
        if all(c in tab[k] for k, c in classes.items()):
            real = _r(base + sum(tab[k][classes[k]] for k in tab))
    return {"ine": l["ine"], "nome": l["equipe"], "tipo": l["tipo"], "pagamento_ok": l["pagamento_ok"], "pendencias": l["pendencias"],
            "pago": pago, "previsto": previsto, "pela_classificacao": real, "maximo": maximo,
            "efeito_avaliacao": None if pago is None or previsto is None else _r(previsto - pago),
            "efeito_transicao": None if previsto is None or real is None else _r(real - previsto),
            "base": base, "base_estimada": estimada, "tabela": tab if completo else {}, "classificacoes": classes,
            "partes": [{"nome": COMP.get(k, k), "pago": l["atual"].get(k), "previsto": l["norma"].get(k)}
                       for k in dict.fromkeys([*l["atual"], *l["norma"]])],
            "observacoes": l["observacoes"]}


def _riscos(eqs: list[dict], planos: list[dict], pago_desconto: float, val: dict | None) -> list[dict]:
    """Cada linha diz se é valor oficial ou estimado. Não se somam: a mesma equipe pode aparecer em mais de um motivo."""
    out = [{"motivo": "Desconto já aplicado na parcela", "equipe": p["dsPlanoOrcamentario"], "ine": None, "valor": abs(p["vlDesconto"]),
            "natureza": "oficial", "detalhe": "Valor integral menos desconto é o efetivo repasse.", "fonte": "e-Gestor, resumo por plano"}
           for p in planos if p.get("vlDesconto")]
    if not out and pago_desconto:
        out.append({"motivo": "Desconto já aplicado na parcela", "equipe": "Município", "ine": None, "valor": abs(pago_desconto),
                    "natureza": "oficial", "detalhe": "Soma dos componentes.", "fonte": "e-Gestor"})
    por = {e["ine"]: e for e in eqs}
    for e in eqs:
        if e["pagamento_ok"] is False:
            out.append({"motivo": "Equipe com pendência no pagamento", "equipe": e["nome"], "ine": e["ine"], "valor": e["previsto"],
                        "natureza": "estimado", "detalhe": "; ".join(e["pendencias"]) + "." + (" O valor é o mensal da equipe sem pendência." if e["previsto"] is not None else
                                                                                   " Sem avaliação da equipe para estimar o valor."),
                        "fonte": "e-Gestor, validação por equipe"})
        if (e["efeito_avaliacao"] or 0) < 0:
            out.append({"motivo": "Classificação caiu na avaliação mais recente", "equipe": e["nome"], "ine": e["ine"],
                        "valor": -e["efeito_avaliacao"], "natureza": "estimado",
                        "detalhe": "Vale quando o Ministério aplicar essa avaliação no pagamento.", "fonte": "SIAPS e portarias vigentes"})
        if (e["efeito_transicao"] or 0) < 0 and e["pagamento_ok"]:
            out.append({"motivo": "Fim da regra de transição", "equipe": e["nome"], "ine": e["ine"], "valor": -e["efeito_transicao"],
                        "natureza": "estimado", "detalhe": "Hoje a equipe recebe como Bom e foi avaliada abaixo disso.",
                        "fonte": "SIAPS e portarias vigentes"})
    for c in (val or {}).get("equipes", []):
        e = por.get(c["ine"])
        if not c["ativa"] or e is None or e["pagamento_ok"] is False:
            continue
        for k in c["criterios"]:
            if k["criterio"].startswith("Risco de suspensão"):
                try:
                    pct = float(k["diferenca"].rstrip("%"))
                except ValueError:
                    continue
                cheio = e["pago"] if e["pago"] is not None else e["previsto"]
                out.append({"motivo": "Falta profissional da equipe mínima no CNES", "equipe": e["nome"], "ine": e["ine"],
                            "valor": None if cheio is None else _r(cheio * pct / 100), "natureza": "estimado",
                            "detalhe": f"{k['exigencia']}. {k['situacao_cnes']}.", "fonte": "CNES e matriz normativa da APS"})
    return sorted(out, key=lambda x: (x["natureza"] != "oficial", -(x["valor"] or 0), x["equipe"] or ""))


async def _historico(db: AsyncSession, municipio_id: int) -> list[dict]:
    regs = (await db.execute(select(EgestorPagamentoConsolidado).where(
        EgestorPagamentoConsolidado.municipio_id == municipio_id))).scalars()
    saida = []
    for c in sorted(regs, key=lambda c: c.nu_parcela):
        if c.planos:
            s = lambda k: _r(sum(p.get(k) or 0 for p in c.planos))                        # noqa: E731
            saida.append({"parcela": c.nu_parcela, "rotulo": _parcela_rotulo(c.nu_parcela), "integral": s("vlIntegral"), "ajuste": s("vlAjuste"),
                          "desconto": s("vlDesconto"), "implantacao": s("vlTotalImplantacao"), "pago": s("vlEfetivoRepasse")})
    return saida


async def painel(db: AsyncSession, municipio_id: int, parcela: str | None = None) -> dict:
    s = await sim.simular(db, municipio_id, parcela)
    if s["situacao_dado"] != "oficial_validado":
        return {"situacao_dado": s["situacao_dado"], "parcelas": s.get("parcelas", []), "lacunas": s.get("lacunas", []) or [s.get("nota")]}
    linhas = [l for l in s["por_equipe"] if l["tipo"] in COMPONENTES_POR_TIPO]
    eqs = [equipe(l, linhas) for l in linhas]
    k = s["kpis"]
    planos = s["planos"]
    pago, implant = k["financiamento_atual_mensal"], k["implantacao_paga_parcela"] or 0
    desconto = _r(sum(p.get("vlDesconto") or 0 for p in planos)) if planos else _r(sum(c["vl_desconto"] or 0 for c in s["componentes"]))
    recorrente = _r(pago - implant)
    pagas = [e for e in eqs if e["pagamento_ok"]]
    ava = _r(sum(e["efeito_avaliacao"] or 0 for e in pagas))
    trans = _r(sum(e["efeito_transicao"] or 0 for e in pagas))
    ganho = _r(sum(e["maximo"] - e["pago"] for e in pagas if e["maximo"] is not None and e["pago"] is not None))
    fora = [e["nome"] or e["ine"] for e in pagas if e["maximo"] is None or e["pago"] is None]
    previsto = _r(recorrente + ava)

    def proj(nome: str, mensal: float, explica: str) -> dict:
        return {"nome": nome, "mensal": mensal, "quadrimestre": _r(mensal * 4), "ano": _r(mensal * 12),
                "diferenca": _r(mensal - recorrente), "explica": explica}

    soma_eq = _r(sum(e["pago"] or 0 for e in pagas))
    return {
        "situacao_dado": "oficial_validado", "parcela": s["parcela"], "parcela_rotulo": s["parcela_rotulo"], "parcelas": s["parcelas"],
        "competencia_cnes": s["competencia_cnes"], "avaliacao": s["perfil"]["quadrimestre_avaliacao"],
        "municipio": {"pago": pago, "pago_fonte": k["financiamento_fonte"], "desconto": desconto, "implantacao": implant,
                      "recorrente": recorrente, "equipes_pago": soma_eq, "outros_pago": _r(recorrente - desconto - soma_eq)},
        "cenarios": [
            proj("Pago hoje, sem implantação", recorrente, "Efetivo repasse da parcela, já com os descontos."),
            proj("Previsto com a avaliação mais recente", previsto, "Muda só onde o Ministério já paga pela classificação de cada equipe."),
            proj("Sem a regra de transição", _r(previsto + trans), "Cada equipe avaliada paga pela própria classificação. Ainda sem data confirmada."),
            proj("Máximo das equipes pagas", _r(recorrente + ganho), "Todas as equipes pagas hoje em Ótimo. Não inclui equipe nova nem fim de descontos.")],
        "fora_do_maximo": fora,
        "sem_detalhe": [f"{l['equipe'] or l['ine']} ({l['tipo']})" for l in s["por_equipe"] if l["tipo"] in SEM_DETALHE and l["pagamento_ok"]],
        "sem_classificacao": [e["nome"] or e["ine"] for e in pagas if e["pela_classificacao"] is None], "equipes": eqs, "riscos": _riscos(eqs, planos, desconto, await cnes_validacao.montar(db, municipio_id)),
        "historico": await _historico(db, municipio_id),
        "conferencia": [{"componente": r["rotulo"], "equipes": r["equipes_pagas"], "pago": r["pago"], "pela_norma": r["esperado"],
                         "regra": r["regra_texto"], "situacao": r["regra"],
                         "norma": next((v["norma"] for c, v in s["parametros_usados"].items() if c.startswith(r["chave"] + ".")), None)}
                        for r in s["desempenho"]["regras"]],
        "lacunas": s["lacunas"], "fontes": s["fontes"]}
