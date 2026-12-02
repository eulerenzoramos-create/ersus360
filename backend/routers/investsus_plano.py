"""
Router: /api/investsus/plano-trabalho — plano de trabalho lido do InvestSUS e simulação interna.

  GET  /{proposta_id}                          última leitura oficial + cenários salvos
  POST /{proposta_id}/leitura                  grava o que o navegador logado no gov.br leu (só GET no portal)
  GET  /{proposta_id}/sugestao?base=           distribuição proporcional ao que o município já planejou ou gastou
  POST /{proposta_id}/simulacoes               cria cenário
  PUT  /{proposta_id}/simulacoes/{id}          altera cenário
  POST /{proposta_id}/simulacoes/{id}/arquivar tira da lista (nada é apagado)

Nada é enviado ao InvestSUS e a simulação não altera o plano oficial nem a execução financeira.
"""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from models.investsus import MonitoramentoInvestSUS, PlanoTrabalho, PropostaInvestSUS
from models.investsus_execucao import AcaoExecucao, FichaExecucao, LancamentoExecucao
from models.investsus_plano import PlanoInvestSUSLeitura, PlanoSimulacao
from routers.auth import ip_de
from routers.investsus import (
    DbDep, UserDep, _dados_fundo, _filtro_escopo, _filtro_visivel, _municipio_id, _pode_sincronizar, aplicar_detalhes,
)
from routers.investsus_propostas_ia import PERFIS_EDICAO, _pode, _prop
from services import investsus_execucao as ex
from services import investsus_plano as pl
from services import propostas_acoes as acoes_svc
from services import propostas_ia as ag
from tenancy.auditoria import registrar_auditoria

router = APIRouter(prefix="/api/investsus/plano-trabalho", tags=["InvestSUS — Plano de trabalho e simulação"])

MAX_LEITURA = 3_000_000  # caracteres de JSON


async def _leitura(db, p) -> PlanoInvestSUSLeitura | None:
    return (await db.execute(select(PlanoInvestSUSLeitura).where(
        PlanoInvestSUSLeitura.municipio_id == p.municipio_id, PlanoInvestSUSLeitura.proposta_id == p.id)
        .order_by(PlanoInvestSUSLeitura.id.desc()).limit(1))).scalar_one_or_none()


def _total(p) -> float:
    return ag.valor_da_proposta(p)


async def _co_proposta(db, p) -> str | None:
    raw = p.payload_original if isinstance(p.payload_original, dict) else {}
    if raw.get("coProposta"):
        return str(raw["coProposta"])
    return (await db.execute(select(MonitoramentoInvestSUS.co_proposta).where(
        MonitoramentoInvestSUS.municipio_id == p.municipio_id,
        MonitoramentoInvestSUS.numero_proposta == p.numero_proposta))).scalars().first()


def _sim_dict(s: PlanoSimulacao, total: float, conteudo: dict | None, naturezas: set[str]) -> dict:
    return {"id": s.id, "nome": s.nome, "observacao": s.observacao, "linhas": s.linhas, "versao": s.versao,
            "criado_por": s.criado_por, "atualizado_por": s.atualizado_por, "atualizado_em": ag._data(s.atualizado_em),
            "resumo": pl.resumir(s.linhas, total, conteudo, naturezas)}


async def _estado(db, p) -> dict:
    lt = await _leitura(db, p)
    conteudo = lt.conteudo if lt else None
    total = _total(p)
    nat = pl.naturezas_disponiveis(conteudo, p.tipo_financiamento)
    cods = {n["codigo"] for n in nat["itens"]}
    sims = (await db.execute(select(PlanoSimulacao).where(
        PlanoSimulacao.municipio_id == p.municipio_id, PlanoSimulacao.proposta_id == p.id,
        PlanoSimulacao.arquivada.is_(False)).order_by(PlanoSimulacao.id))).scalars().all()
    chave, _, _ = await ag.regra_da(db, p)
    return {
        "proposta": {"id": p.id, "numero": p.numero_proposta, "valor": total, "situacao_oficial": p.situacao_original,
                     "exercicio": p.exercicio, "componente": p.componente, "co_proposta": await _co_proposta(db, p)},
        "leitura": {"lida_em": ag._data(lt.lida_em), "lida_por": lt.lida_por, **conteudo} if lt else None,
        "naturezas": nat, "origens": pl.ORIGENS,
        "acoes_referencia": [a["rotulo"] for a in acoes_svc.opcoes(chave)["acoes"]],
        "simulacoes": [_sim_dict(s, total, conteudo, cods) for s in sims],
    }


@router.get("/{proposta_id}")
async def ver(proposta_id: int, db: DbDep, user: UserDep):
    return await _estado(db, await _prop(db, user, proposta_id))


@router.post("/{proposta_id}/leitura")
async def gravar_leitura(proposta_id: int, payload: dict, request: Request, db: DbDep, user: UserDep):
    """Recebe a resposta bruta do portal, confere proposta e Fundo, tira dado pessoal e guarda a fotografia."""
    _pode_sincronizar(user)
    p = await _prop(db, user, proposta_id)
    if len(json.dumps(payload, default=str)) > MAX_LEITURA:
        raise HTTPException(413, "Leitura grande demais.")
    if str(payload.get("numero") or "").strip() != p.numero_proposta:
        raise HTTPException(422, "O número lido não é o desta proposta.")
    fundo = await _dados_fundo(db, p.municipio_id)
    try:
        conteudo = pl.normalizar_leitura(payload, fundo["cnpj"])
    except (ValueError, TypeError, AttributeError, KeyError) as e:
        raise HTTPException(422, str(e) if isinstance(e, ValueError) else "O InvestSUS respondeu em formato não esperado.") from e
    bruto = pl.sem_dado_pessoal({k: payload.get(k) for k in ("cadastro", "planos", "catalogos")})
    db.add(PlanoInvestSUSLeitura(municipio_id=p.municipio_id, proposta_id=p.id, lida_por=user.nome, conteudo=conteudo, bruto=bruto))
    # Mesmas seções do detalhe (objeto, PAS, unidades, plano já lançado): regra única em aplicar_detalhes (que confirma a transação)
    await aplicar_detalhes(db, p.municipio_id, fundo["cnpj"], [{
        "numero": p.numero_proposta, "cadastro": bruto["cadastro"], "planos": bruto["planos"] or []}], user.nome or "usuario")
    await registrar_auditoria(db, "PLANO_INVESTSUS_LEITURA", usuario=user, tabela="is_plano_leituras", registro_id=p.id,
                              detalhe=p.numero_proposta, ip=ip_de(request))
    return await _estado(db, await _prop(db, user, proposta_id))


# ── Sugestão de partida (só com dado do próprio município) ─────────────────────

async def _base_planos(db, p) -> tuple[list[dict], list[str]]:
    """Planos oficiais de outras propostas do mesmo tipo: ação × participação da natureza no mesmo plano."""
    props = (await db.execute(select(PropostaInvestSUS).options(
        selectinload(PropostaInvestSUS.naturezas_despesa),
        selectinload(PropostaInvestSUS.planos_trabalho).selectinload(PlanoTrabalho.acoes))
        .where(PropostaInvestSUS.municipio_id == p.municipio_id, PropostaInvestSUS.id != p.id,
               _filtro_escopo(), _filtro_visivel()))).scalars().unique().all()
    pesos: dict[tuple, dict] = {}
    fontes = []
    for q in props:
        if ex.destinacao_automatica(q) != ex.destinacao_automatica(p):
            continue
        acoes = [a for t in q.planos_trabalho if t.id_externo for a in t.acoes if a.id_externo and a.valor > 0]
        nats = [n for n in q.naturezas_despesa if n.valor_previsto > 0]
        soma = sum(n.valor_previsto for n in nats)
        if not acoes or not soma:
            continue
        fontes.append(q.numero_proposta)
        for a in acoes:
            x = pesos.setdefault((a.categoria, a.descricao), {"acao": a.descricao, "grupo": a.categoria, "pesos": defaultdict(float)})
            for n in nats:
                x["pesos"][n.codigo] += a.valor * n.valor_previsto / soma
    return list(pesos.values()), fontes


async def _base_gastos(db, p) -> tuple[list[dict], list[str]]:
    """Pagamentos e notas fiscais lançados no ERSUS360 (Repasses e Planos), por ação e natureza."""
    linhas = (await db.execute(select(LancamentoExecucao, AcaoExecucao, PropostaInvestSUS)
              .join(AcaoExecucao, LancamentoExecucao.acao_id == AcaoExecucao.id)
              .join(FichaExecucao, LancamentoExecucao.ficha_id == FichaExecucao.id)
              .join(PropostaInvestSUS, FichaExecucao.proposta_id == PropostaInvestSUS.id)
              .where(PropostaInvestSUS.municipio_id == p.municipio_id, LancamentoExecucao.municipio_id == p.municipio_id,
                     PropostaInvestSUS.id != p.id, LancamentoExecucao.cancelado.is_(False),
                     LancamentoExecucao.tipo.in_(sorted(ex.TIPOS_PAGO)), _filtro_escopo(), _filtro_visivel()))).all()
    pesos: dict[tuple, dict] = {}
    fontes: dict[str, None] = {}
    for lc, a, q in linhas:
        nat = lc.natureza_despesa or a.natureza_despesa
        if not nat or ex.destinacao_automatica(q) != ex.destinacao_automatica(p):
            continue
        fontes[q.numero_proposta] = None
        x = pesos.setdefault((a.grupo, a.descricao), {"acao": a.descricao, "grupo": a.grupo, "pesos": defaultdict(float)})
        x["pesos"][nat] += lc.valor * ex.TIPOS_LANCAMENTO[lc.tipo][1]
    return list(pesos.values()), list(fontes)


async def _base_elaboracao(db, p) -> list[dict]:
    """Aba Ações da proposta com IA: valores do próprio município, sem rateio."""
    el = await ag.obter(db, p.municipio_id, p, None, criar=False)
    out = []
    for a in ((el.declaracoes or {}).get("acoes") or []) if el else []:
        valores: dict[str, float] = defaultdict(float)
        for z in a.get("despesas") or []:
            if z.get("natureza") and (z.get("valor") or 0) > 0:
                valores[z["natureza"]] += float(z["valor"])
        nome = acoes_svc.rotulo(a, el.regra)
        if nome and valores:
            out.append({"acao": nome[:300], "grupo": None, "quadro": pl.QUADRO_PADRAO, "origem": "elaboracao", "id_oficial": None,
                        "valores": {n: round(v, 2) for n, v in valores.items()}})
    return out


@router.get("/{proposta_id}/sugestao")
async def sugestao(proposta_id: int, db: DbDep, user: UserDep, base: Literal["planos", "gastos", "elaboracao"] = Query("planos"),
                   programa: str | None = Query(None, max_length=300)):
    p = await _prop(db, user, proposta_id)
    lt = await _leitura(db, p)
    conteudo = lt.conteudo if lt else None
    ok = {n["codigo"] for n in pl.naturezas_disponiveis(conteudo, p.tipo_financiamento)["itens"]}
    fontes: list[str] = []
    descartadas: list[str] = []
    if base == "elaboracao":
        linhas = await _base_elaboracao(db, p)
        metodo = "Valores digitados na aba Ações da proposta com IA, sem cálculo."
    else:
        linhas, fontes = await (_base_planos if base == "planos" else _base_gastos)(db, p)
        # Natureza fora da lista desta proposta não entra no rateio (é dita na resposta)
        descartadas = sorted({n for x in linhas for n, v in x["pesos"].items() if n not in ok and v > 0})
        linhas = pl.ratear([{"acao": x["acao"], "grupo": x["grupo"], "quadro": pl.QUADRO_PADRAO, "origem": "historico",
                             "id_oficial": None, "pesos": {n: v for n, v in x["pesos"].items() if n in ok}} for x in linhas], _total(p))
        metodo = ("Proporção dos planos oficiais de outras propostas do município do mesmo tipo. Como o InvestSUS não cruza ação e "
                  "natureza, cada ação recebeu a mesma divisão de naturezas do plano de onde veio." if base == "planos" else
                  "Proporção dos pagamentos e notas fiscais lançados em Repasses e Planos, por ação e natureza.")
    linhas = pl.casar_oficial(linhas, conteudo, programa)
    if len({(x["quadro"], x["grupo"], x["acao"]) for x in linhas}) < len(linhas):  # ações que viraram a mesma do catálogo
        junto: dict[tuple, dict] = {}
        for x in linhas:
            y = junto.setdefault((x["quadro"], x["grupo"], x["acao"]), {**x, "valores": defaultdict(int)})
            for n, v in x["valores"].items():
                y["valores"][n] += pl.cent(v)
        linhas = [{**y, "valores": {n: c / 100 for n, c in y["valores"].items()}} for y in junto.values()]
    filtro = None
    programas = {a["programa"] for a in pl.oficiais_por_id(conteudo).values()}
    if base != "elaboracao" and programa and programa in programas:
        filtro = pl.restringir_ao_programa(linhas, conteudo, programa, _total(p))
        linhas = filtro.pop("linhas")
    return {"base": base, "linhas": linhas, "fontes": fontes, "metodo": metodo, "naturezas_descartadas": descartadas,
            "programa": programa if filtro else None, **(filtro or {"fora_do_programa": [], "ajuste": None, "sem_destino": 0}),
            "aviso": "Estimativa do ERSUS360 para ponto de partida. Não é dado do InvestSUS."}


# ── Cenários ───────────────────────────────────────────────────────────────────

class SimulacaoIn(BaseModel):
    nome: str = Field(min_length=1, max_length=120)
    observacao: str | None = Field(None, max_length=2000)
    linhas: list[dict] = Field(max_length=pl.MAX_LINHAS)
    versao: int | None = None


async def _preparar(db, p, body: SimulacaoIn, atual: PlanoSimulacao | None) -> tuple[str, list[dict]]:
    nome = body.nome.strip()
    if not nome:
        raise HTTPException(422, "Informe o nome do cenário.")
    if _total(p) <= 0:
        raise HTTPException(422, "A proposta está sem valor.")
    repetido = (await db.execute(select(PlanoSimulacao.id).where(
        PlanoSimulacao.municipio_id == p.municipio_id, PlanoSimulacao.proposta_id == p.id, PlanoSimulacao.nome == nome,
        PlanoSimulacao.arquivada.is_(False), PlanoSimulacao.id != (atual.id if atual else 0)))).scalars().first()
    if repetido:
        raise HTTPException(409, "Já existe um cenário com esse nome.")
    lt = await _leitura(db, p)
    conteudo = lt.conteudo if lt else None
    ok = {n["codigo"] for n in pl.naturezas_disponiveis(conteudo, p.tipo_financiamento)["itens"]}
    # Natureza já salva que saiu da lista oficial continua editável e vira aviso no resumo
    ok |= {n for x in (atual.linhas if atual else []) for n in x["valores"]}
    try:
        return nome, pl.normalizar_linhas(body.linhas, ok, _total(p), pl.oficiais_por_id(conteudo))
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


async def _sim(db, p, sid: int) -> PlanoSimulacao:
    s = (await db.execute(select(PlanoSimulacao).where(
        PlanoSimulacao.id == sid, PlanoSimulacao.municipio_id == p.municipio_id, PlanoSimulacao.proposta_id == p.id,
        PlanoSimulacao.arquivada.is_(False)))).scalar_one_or_none()
    if s is None:
        raise HTTPException(404, "Cenário não encontrado")
    return s


async def _auditar(db, user, request, acao: str, p, s: PlanoSimulacao) -> None:
    await registrar_auditoria(db, acao, usuario=user, tabela="is_plano_simulacoes", registro_id=s.id,
                              detalhe=f"{p.numero_proposta}: {s.nome}"[:300], ip=ip_de(request))


@router.post("/{proposta_id}/simulacoes", status_code=201)
async def criar(proposta_id: int, body: SimulacaoIn, request: Request, db: DbDep, user: UserDep):
    _pode(user, PERFIS_EDICAO, "salvar simulações")
    p = await _prop(db, user, proposta_id)
    nome, linhas = await _preparar(db, p, body, None)
    s = PlanoSimulacao(municipio_id=p.municipio_id, proposta_id=p.id, nome=nome, observacao=(body.observacao or "").strip() or None,
                       linhas=linhas, criado_por=user.nome, atualizado_por=user.nome)
    db.add(s)
    await db.commit()
    await _auditar(db, user, request, "PLANO_SIMULACAO_CRIAR", p, s)
    return {"id": s.id, **await _estado(db, p)}


@router.put("/{proposta_id}/simulacoes/{sid}")
async def alterar(proposta_id: int, sid: int, body: SimulacaoIn, request: Request, db: DbDep, user: UserDep):
    _pode(user, PERFIS_EDICAO, "salvar simulações")
    p = await _prop(db, user, proposta_id)
    s = await _sim(db, p, sid)
    if body.versao != s.versao:
        raise HTTPException(409, "Este cenário foi alterado por outra pessoa. Recarregue antes de salvar.")
    s.nome, s.linhas = await _preparar(db, p, body, s)
    s.observacao = (body.observacao or "").strip() or None
    s.versao += 1
    s.atualizado_por, s.atualizado_em = user.nome, datetime.utcnow()
    await db.commit()
    await _auditar(db, user, request, "PLANO_SIMULACAO_EDITAR", p, s)
    return {"id": s.id, **await _estado(db, p)}


@router.post("/{proposta_id}/simulacoes/{sid}/arquivar")
async def arquivar(proposta_id: int, sid: int, request: Request, db: DbDep, user: UserDep):
    _pode(user, PERFIS_EDICAO, "arquivar simulações")
    p = await _prop(db, user, proposta_id)
    s = await _sim(db, p, sid)
    s.arquivada = True
    s.atualizado_por, s.atualizado_em = user.nome, datetime.utcnow()
    await db.commit()
    await _auditar(db, user, request, "PLANO_SIMULACAO_ARQUIVAR", p, s)
    return await _estado(db, p)
