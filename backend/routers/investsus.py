"""
Router: /api/investsus — INVESTSUS 360: propostas FEDERAIS do Fundo Municipal de Saúde

Escopo desta etapa (services/investsus_federal.py): somente recursos do Governo Federal
— Emendas RP 6 (individual), RP 7 (bancada), RP 8 (comissão) e Recursos de Programa
(Outros) do Ministério da Saúde. Emendas estaduais não são captadas nem exibidas.

Captação: sincronização com o InvestSUS (acesso gov.br do município), relay pelo
navegador, Portal da Transparência (complemento) e cadastro/importação manual auditável.
"""
from __future__ import annotations
import logging
from datetime import date, datetime
from typing import Annotated, Any
from fastapi import APIRouter, Depends, HTTPException, Query, Body
from pydantic import BaseModel, field_validator
from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from database import get_db
from routers.auth import get_current_user, UserOut
from models.investsus import (
    PropostaInvestSUS, HistoricoSituacao, Parlamentar, ProgramaInvestSUS,
    UnidadeBeneficiada, PlanoTrabalho, AcaoServico, NaturezaDespesa,
    Parecer, PagamentoInvestSUS, AlertaInvestSUS, DocumentoInvestSUS,
    AtualizacaoManual, SituacaoNormalizada, TipoEmenda, SnapshotInvestSUS,
    NivelAlertaInvest, TipoParecer, ResultadoParecer, OrigemAtualizacao,
)
from services import investsus_federal as fed
from tenancy.contexto import IBGE_LEGADO, MunicipioContexto, municipio_atual

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/investsus", tags=["InvestSUS"])
DbDep = Annotated[AsyncSession, Depends(get_db)]
UserDep = Annotated[UserOut, Depends(get_current_user)]


# ── Schemas Pydantic ──────────────────────────────────────────────────────────

class PropostaCreate(BaseModel):
    numero_proposta: str
    numero_emenda: str | None = None
    numero_instrumento: str | None = None
    numero_processo: str | None = None
    exercicio: int | None = None
    parlamentar_id: int | None = None
    programa_id: int | None = None
    tipo_emenda: str = "individual"
    modalidade: str | None = None          # rp6 | rp7 | rp8 | programa (padrão: derivado de tipo_emenda)
    esfera: str = fed.ESFERA_FEDERAL       # somente "federal" nesta etapa
    observacoes_internas: str | None = None
    prioridade: str | None = None
    objeto: str | None = None
    finalidade: str | None = None
    tipo_objeto: str | None = None
    modalidade_transferencia: str | None = None
    bloco_financiamento: str | None = None
    componente: str | None = None
    tipo_financiamento: str | None = None
    acao_orcamentaria: str | None = None
    entidade_nome: str | None = None
    entidade_cnpj: str | None = None
    entidade_municipio: str | None = None
    entidade_uf: str | None = None
    fundo_saude: str | None = None
    responsavel_legal: str | None = None
    valor_indicado: float = 0.0
    valor_proposta: float = 0.0
    valor_aprovado: float = 0.0
    valor_empenhado: float = 0.0
    valor_pago: float = 0.0
    situacao_original: str | None = None
    situacao_normalizada: str = "recurso_disponivel"
    portaria_numero: str | None = None
    portaria_data: str | None = None
    empenho_numero: str | None = None
    empenho_data: str | None = None
    conta_bancaria: str | None = None
    responsavel_interno: str | None = None
    prazo_vigencia: str | None = None
    digisus_diretriz: str | None = None
    digisus_objetivo: str | None = None
    digisus_meta: str | None = None
    digisus_exercicio: int | None = None
    justificativa: str | None = None
    fonte_dado: str | None = None


class PropostaUpdate(BaseModel):
    objeto: str | None = None
    finalidade: str | None = None
    situacao_original: str | None = None
    situacao_normalizada: str | None = None
    valor_indicado: float | None = None
    valor_proposta: float | None = None
    valor_aprovado: float | None = None
    valor_empenhado: float | None = None
    valor_pago: float | None = None
    valor_executado: float | None = None
    saldo_bancario: float | None = None
    rendimentos: float | None = None
    perc_fisico: float | None = None
    perc_financeiro: float | None = None
    portaria_numero: str | None = None
    portaria_data: str | None = None
    empenho_numero: str | None = None
    empenho_data: str | None = None
    conta_bancaria: str | None = None
    responsavel_interno: str | None = None
    prazo_vigencia: str | None = None
    digisus_diretriz: str | None = None
    digisus_objetivo: str | None = None
    digisus_meta: str | None = None
    digisus_exercicio: int | None = None
    digisus_situacao_vinculacao: str | None = None
    digisus_justificativa: str | None = None
    digisus_verificado_em: str | None = None
    digisus_verificado_por: str | None = None
    justificativa: str | None = None
    fonte_dado: str | None = None
    numero_instrumento: str | None = None
    numero_processo: str | None = None
    # informações internas (não vêm da fonte oficial; a sincronização não sobrescreve)
    modalidade: str | None = None
    observacoes_internas: str | None = None
    prioridade: str | None = None


class RespostaDiligencia(BaseModel):
    data_resposta: str
    resposta_texto: str | None = None
    situacao_resposta: str = "respondida"


class PareceCreate(BaseModel):
    area_responsavel: str | None = None
    sigla_area: str | None = None
    data_parecer: str | None = None
    tipo: str = "merito"
    resultado: str = "pendente"
    texto: str | None = None
    numero_parecer: str | None = None
    responsavel: str | None = None
    eh_diligencia: bool = False
    prazo_resposta: str | None = None


class PagamentoCreate(BaseModel):
    ordem_bancaria: str | None = None
    data_pagamento: str | None = None
    valor: float
    parcela: int | None = None
    conta_bancaria: str | None = None
    situacao: str | None = None


class AtualizacaoCreate(BaseModel):
    data_consulta: str
    situacao_encontrada: str | None = None
    observacoes: str | None = None
    origem: str = "manual"


class UnidadeCreate(BaseModel):
    cnes: str | None = None
    nome_estabelecimento: str | None = None
    municipio: str | None = None
    tipo_estabelecimento: str | None = None
    esfera_gestao: str | None = None
    valor_destinado: float = 0.0
    objeto_destinado: str | None = None


class NaturezaCreate(BaseModel):
    codigo: str
    descricao: str | None = None
    categoria_economica: str | None = None
    grupo: str | None = None
    modalidade_aplicacao: str | None = None
    elemento: str | None = None
    valor_previsto: float = 0.0


class AlertaResolverBody(BaseModel):
    observacao: str | None = None


# ── Helpers ───────────────────────────────────────────────────────────────────

def _municipio_id(user: UserOut) -> int:
    """Município da sessão — nunca um valor padrão nem vindo do cliente."""
    mid = getattr(user, "municipio_id", None)
    if not mid:
        raise HTTPException(409, "MUNICIPIO_NAO_SELECIONADO: selecione um município para continuar")
    return mid


# Classificação de situação e modalidade: services/investsus_federal.py (fonte única das regras).


def _modalidade_de(p: PropostaInvestSUS) -> str:
    """Modalidade gravada; registros anteriores à coluna derivam do tipo legado."""
    if p.modalidade:
        return p.modalidade
    tipo = p.tipo_emenda.value if p.tipo_emenda else None
    return fed.modalidade_de_tipo_emenda(tipo) or fed.MODALIDADE_A_CLASSIFICAR


def _tipo_recurso(chave) -> str | None:
    from services.relatorio_modelo_investsus import tipo_recurso_valido
    try:
        return tipo_recurso_valido(chave)
    except ValueError as e:
        raise HTTPException(422, str(e))


def _do_tipo(props, chave: str | None):
    """Filtro por tipo de recurso (modalidade RP e componente/tipo oficial gravados)."""
    if not chave:
        return list(props)
    from services.relatorio_modelo_investsus import casa_tipo_recurso
    from services.relatorio_modelo_investsus import programas_oficiais_de
    return [p for p in props if casa_tipo_recurso(chave, _modalidade_de(p), p.componente, p.payload_original,
                                                  programas_oficiais_de(p))]


def _filtro_escopo():
    """Somente propostas de esfera habilitada (federal). Linhas antigas sem esfera = federal."""
    return or_(PropostaInvestSUS.esfera.is_(None), PropostaInvestSUS.esfera.in_(sorted(fed.ESFERAS_HABILITADAS)))


def _filtro_periodo():
    """Só os exercícios acompanhados (ano atual e anterior). Proposta sem exercício fica."""
    return or_(PropostaInvestSUS.exercicio.is_(None),
               PropostaInvestSUS.exercicio.in_(fed.exercicios_acompanhados()))


def _filtro_visivel():
    """O que o InvestSUS mostra: exercícios acompanhados, sem canceladas e sem as propostas
    que a conferência não achou na lista oficial. As demais ficam gravadas, mas ocultas."""
    return and_(
        _filtro_periodo(),
        PropostaInvestSUS.situacao_normalizada.not_in(
            [SituacaoNormalizada(s) for s in fed.situacoes_da_fase("cancelada")]),
        or_(PropostaInvestSUS.conferencia_investsus.is_(None),
            PropostaInvestSUS.conferencia_investsus != "nao_encontrada"),
    )


def _filtro_na_lista_oficial():
    """Exclui o que a conferência não achou na lista oficial do InvestSUS (ex.: emendas do Portal
    da Transparência sem proposta). Canceladas continuam — cada tela decide se as considera."""
    return or_(PropostaInvestSUS.conferencia_investsus.is_(None),
               PropostaInvestSUS.conferencia_investsus != "nao_encontrada")


def _ids_no_periodo(mid: int):
    return select(PropostaInvestSUS.id).where(PropostaInvestSUS.municipio_id == mid, _filtro_visivel())


def _filtrar_modalidade_fase(stmt, modalidade: str | None, fase: str | None):
    if modalidade:
        _modalidade_valida(modalidade)
        stmt = stmt.where(PropostaInvestSUS.modalidade == modalidade)
    if fase:
        if fase not in fed.FASES:
            raise HTTPException(422, f"Fase inválida: {fase}")
        stmt = stmt.where(PropostaInvestSUS.situacao_normalizada.in_(
            [SituacaoNormalizada(s) for s in fed.situacoes_da_fase(fase)]))
    return stmt


def _prop_dict(p: PropostaInvestSUS) -> dict:
    modalidade = _modalidade_de(p)
    sit = p.situacao_normalizada.value if p.situacao_normalizada else None
    fase = fed.fase_de(sit)
    parl = None
    if p.parlamentar:
        parl = {"id": p.parlamentar.id, "nome": p.parlamentar.nome, "partido": p.parlamentar.partido, "uf": p.parlamentar.uf}
    prog = None
    if p.programa:
        prog = {"id": p.programa.id, "nome": p.programa.nome, "bloco": p.programa.bloco}
    return {
        "id": p.id,
        "municipio_id": p.municipio_id,
        "numero_proposta": p.numero_proposta,
        "numero_emenda": p.numero_emenda,
        "numero_instrumento": p.numero_instrumento,
        "numero_processo": p.numero_processo,
        "exercicio": p.exercicio,
        "tipo_emenda": p.tipo_emenda.value if p.tipo_emenda else None,
        "esfera": p.esfera or fed.ESFERA_FEDERAL,
        "modalidade": modalidade,
        "modalidade_rotulo": fed.MODALIDADES.get(modalidade, {}).get("rotulo", "A classificar"),
        "fase": fase,
        "fase_rotulo": fed.FASES.get(fase or "", "Não identificada"),
        "observacoes_internas": p.observacoes_internas,
        "prioridade": p.prioridade,
        "parlamentar": parl,
        "programa": prog,
        "entidade_nome": p.entidade_nome,
        "entidade_cnpj": p.entidade_cnpj,
        "entidade_municipio": p.entidade_municipio,
        "entidade_uf": p.entidade_uf,
        "fundo_saude": p.fundo_saude,
        "objeto": p.objeto,
        "finalidade": p.finalidade,
        "tipo_objeto": p.tipo_objeto,
        "modalidade_transferencia": p.modalidade_transferencia,
        "bloco_financiamento": p.bloco_financiamento,
        "componente": p.componente,
        "tipo_financiamento": p.tipo_financiamento,
        "acao_orcamentaria": p.acao_orcamentaria,
        "valor_indicado": p.valor_indicado,
        "valor_proposta": p.valor_proposta,
        "valor_aprovado": fed.valor_aprovado_efetivo(p),
        "valor_aprovado_situacao": fed.situacao_valor_aprovado(p),
        "valor_empenhado": p.valor_empenhado,
        "valor_pago": p.valor_pago,
        "valor_executado": p.valor_executado,
        "saldo_bancario": p.saldo_bancario,
        "rendimentos": p.rendimentos,
        "valor_devolvido": p.valor_devolvido,
        "saldo_executar": p.saldo_executar,
        "perc_fisico": p.perc_fisico,
        "perc_financeiro": p.perc_financeiro,
        "situacao_original": p.situacao_original,
        "situacao_normalizada": p.situacao_normalizada.value if p.situacao_normalizada else None,
        "portaria_numero": p.portaria_numero,
        "portaria_data": str(p.portaria_data) if p.portaria_data else None,
        "empenho_numero": p.empenho_numero,
        "empenho_data": str(p.empenho_data) if p.empenho_data else None,
        "conta_bancaria": p.conta_bancaria,
        "responsavel_interno": p.responsavel_interno,
        "prazo_vigencia": str(p.prazo_vigencia) if p.prazo_vigencia else None,
        "digisus_exercicio": p.digisus_exercicio,
        "digisus_diretriz": p.digisus_diretriz,
        "digisus_objetivo": p.digisus_objetivo,
        "digisus_meta": p.digisus_meta,
        "digisus_indicador": p.digisus_indicador,
        "digisus_acao": p.digisus_acao,
        "digisus_situacao_vinculacao": p.digisus_situacao_vinculacao,
        "digisus_justificativa": p.digisus_justificativa,
        "digisus_verificado_em": str(p.digisus_verificado_em) if p.digisus_verificado_em else None,
        "digisus_verificado_por": p.digisus_verificado_por,
        "justificativa": p.justificativa,
        "fonte_dado": p.fonte_dado,
        "responsavel_legal": p.responsavel_legal,
        "situacao_cadastral": p.situacao_cadastral,
        "situacao_habilitacao": p.situacao_habilitacao,
        "ultima_consulta_investsus": str(p.ultima_consulta_investsus) if p.ultima_consulta_investsus else None,
        "criado_por": p.criado_por,
        "criado_em": p.criado_em.isoformat() if p.criado_em else None,
        "atualizado_em": p.atualizado_em.isoformat() if p.atualizado_em else None,
        "total_alertas_abertos": sum(1 for a in p.alertas_investsus if not a.resolvido) if p.alertas_investsus else 0,
        "payload_original": p.payload_original,
        "conferencia_investsus": p.conferencia_investsus,
    }


# ── Dashboard ─────────────────────────────────────────────────────────────────

FASES_DESCONSIDERADAS = {"cancelada", "rejeitada"}


def _saldo_a_receber(p: PropostaInvestSUS) -> float:
    """Quanto da emenda ainda falta o FNS repassar: aprovado (ou indicado, se ainda não aprovado) − pago."""
    base = fed.valor_aprovado_efetivo(p) or p.valor_indicado or 0
    return max(0.0, base - (p.valor_pago or 0))


def _resumo_modalidades(acumulado: dict[str, dict]) -> list[dict]:
    """As quatro modalidades sempre aparecem (mesmo zeradas); "a classificar" só se houver."""
    saida = []
    for chave, info in fed.MODALIDADES.items():
        v = acumulado.get(chave) or {"qtd": 0, "valor_indicado": 0.0, "valor_aprovado": 0.0,
                                     "valor_pago": 0.0, "saldo_a_receber": 0.0}
        saida.append({"modalidade": chave, "rotulo": info["rotulo"], **v})
    pend = acumulado.get(fed.MODALIDADE_A_CLASSIFICAR)
    if pend:
        saida.append({"modalidade": fed.MODALIDADE_A_CLASSIFICAR, "rotulo": "A classificar", **pend})
    return saida


@router.get("/dashboard")
async def dashboard(
    db: DbDep,
    user: UserDep,
    exercicio: int = Query(None, description="Ano do exercício; com `mes`, ano do repasse"),
    modalidade: str = Query(None),
    mes: int = Query(None, ge=1, le=12, description="Mês do repasse do FNS (exige `exercicio`)"),
    tipo_recurso: str = Query(None, description="pap | mac | programa | coletivas | rp6 | rp7 | rp8 | programa_outros"),
):
    """Com `mes`, o filtro é o mês do pagamento: entram as propostas com repasse do FNS
    naquele mês/ano (qualquer exercício) e "pago" é só o valor repassado no mês.
    Indicado, aprovado e executado continuam sendo os totais dessas propostas."""
    mid = _municipio_id(user)
    tipo_recurso = _tipo_recurso(tipo_recurso)
    if mes and not exercicio:
        raise HTTPException(422, "Escolha o ano para filtrar por mês.")
    stmt = (select(PropostaInvestSUS).options(selectinload(PropostaInvestSUS.programa))
            .where(PropostaInvestSUS.municipio_id == mid, _filtro_escopo(), _filtro_visivel()))
    pago_no_mes: dict[int, float] | None = None
    sem_data_pagamento = 0
    if mes:
        inicio = date(exercicio, mes, 1)
        fim = date(exercicio + (mes == 12), mes % 12 + 1, 1)
        linhas = (await db.execute(
            select(PagamentoInvestSUS.proposta_id, func.sum(PagamentoInvestSUS.valor))
            .join(PropostaInvestSUS, PropostaInvestSUS.id == PagamentoInvestSUS.proposta_id)
            .where(PropostaInvestSUS.municipio_id == mid, PagamentoInvestSUS.data_pagamento >= inicio,
                   PagamentoInvestSUS.data_pagamento < fim)
            .group_by(PagamentoInvestSUS.proposta_id))).all()
        pago_no_mes = {pid: float(v or 0) for pid, v in linhas}
        stmt = stmt.where(PropostaInvestSUS.id.in_(list(pago_no_mes) or [-1]))
        # Pago no InvestSUS sem repasse com data gravado: não dá para saber o mês.
        com_data = select(PagamentoInvestSUS.proposta_id).where(PagamentoInvestSUS.data_pagamento.is_not(None))
        sem_data_pagamento = (await db.execute(
            select(func.count(PropostaInvestSUS.id)).where(
                PropostaInvestSUS.municipio_id == mid, _filtro_escopo(), _filtro_visivel(), PropostaInvestSUS.valor_pago > 0,
                PropostaInvestSUS.id.not_in(com_data)))).scalar() or 0
    elif exercicio:
        stmt = stmt.where(PropostaInvestSUS.exercicio == exercicio)
    stmt = _filtrar_modalidade_fase(stmt, modalidade, None)

    result = await db.execute(stmt)
    todas = _do_tipo(result.scalars().all(), tipo_recurso)
    # Canceladas e rejeitadas não entram em nenhum total do painel; só são contadas à parte.
    props, fora, nao_encontradas = [], [], []
    for p in todas:
        sit = p.situacao_normalizada.value if p.situacao_normalizada else None
        if p.conferencia_investsus == "nao_encontrada":
            nao_encontradas.append(p)   # não está na lista oficial do InvestSUS: fora dos totais
            continue
        (fora if fed.fase_de(sit) in FASES_DESCONSIDERADAS else props).append(p)
    desconsideradas: dict[str, dict] = {}
    for p in fora:
        fs = fed.fase_de(p.situacao_normalizada.value)
        d = desconsideradas.setdefault(fs, {"fase": fs, "rotulo": fed.FASES[fs], "qtd": 0, "valor_indicado": 0.0})
        d["qtd"] += 1
        d["valor_indicado"] += p.valor_indicado or 0

    def _pago(p) -> float:
        return pago_no_mes.get(p.id, 0.0) if pago_no_mes is not None else p.valor_pago

    total_indicado = sum(p.valor_indicado for p in props)
    total_proposta = sum(p.valor_proposta for p in props)
    total_aprovado = sum(fed.valor_aprovado_efetivo(p) for p in props)
    total_empenhado = sum(p.valor_empenhado for p in props)
    total_pago = sum(_pago(p) for p in props)
    total_executado = sum(p.valor_executado for p in props)
    # Saldo a executar usa o pago acumulado das propostas, nunca só o do mês.
    pago_acumulado = sum(p.valor_pago for p in props)
    saldo_executar = max(0.0, pago_acumulado - total_executado)
    saldo_a_receber = sum(_saldo_a_receber(p) for p in props)

    por_situacao: dict[str, int] = {}
    por_programa: dict[str, float] = {}
    por_componente: dict[str, float] = {}
    por_tipo: dict[str, float] = {}
    por_modalidade: dict[str, dict] = {}
    por_fase: dict[str, int] = {}

    # Alertas
    stmt_alertas = select(func.count(AlertaInvestSUS.id)).where(
        and_(AlertaInvestSUS.municipio_id == mid, AlertaInvestSUS.resolvido == False,
             AlertaInvestSUS.proposta_id.in_(_ids_no_periodo(mid)))
    )
    r_al = await db.execute(stmt_alertas)
    alertas_abertos = r_al.scalar() or 0

    stmt_crit = select(func.count(AlertaInvestSUS.id)).where(
        and_(
            AlertaInvestSUS.municipio_id == mid,
            AlertaInvestSUS.resolvido == False,
            AlertaInvestSUS.nivel == NivelAlertaInvest.CRITICO,
            AlertaInvestSUS.proposta_id.in_(_ids_no_periodo(mid)),
        )
    )
    r_crit = await db.execute(stmt_crit)
    alertas_criticos = r_crit.scalar() or 0

    for p in props:
        sn = p.situacao_normalizada.value if p.situacao_normalizada else "desconhecido"
        por_situacao[sn] = por_situacao.get(sn, 0) + 1

        pnome = (p.programa.nome if p.programa else None) or "Não informado"
        por_programa[pnome] = por_programa.get(pnome, 0) + fed.valor_aprovado_efetivo(p)

        comp = p.componente or "Não informado"
        por_componente[comp] = por_componente.get(comp, 0) + fed.valor_aprovado_efetivo(p)

        te = p.tipo_emenda.value if p.tipo_emenda else "outro"
        por_tipo[te] = por_tipo.get(te, 0) + p.valor_indicado

        md = _modalidade_de(p)
        acc = por_modalidade.setdefault(md, {"qtd": 0, "valor_indicado": 0.0, "valor_aprovado": 0.0,
                                             "valor_pago": 0.0, "saldo_a_receber": 0.0})
        acc["qtd"] += 1
        acc["valor_indicado"] += p.valor_indicado
        acc["valor_aprovado"] += fed.valor_aprovado_efetivo(p)
        acc["valor_pago"] += _pago(p)
        acc["saldo_a_receber"] += _saldo_a_receber(p)

        fs = fed.fase_de(sn) or "nao_identificada"
        por_fase[fs] = por_fase.get(fs, 0) + 1

    return {
        "municipio_id": mid,
        "total_propostas": len(props),
        # como a lista do InvestSUS: ativas + rejeitadas (rejeitada não soma valores)
        "total_investsus": len(props) + desconsideradas.get("rejeitada", {}).get("qtd", 0),
        "rejeitadas": desconsideradas.get("rejeitada", {}).get("qtd", 0),
        "total_indicado": total_indicado,
        "total_proposta": total_proposta,
        "total_aprovado": total_aprovado,
        "total_empenhado": total_empenhado,
        "total_pago": total_pago,
        "total_executado": total_executado,
        "saldo_executar": saldo_executar,
        "saldo_a_receber": saldo_a_receber,
        "nao_encontradas_investsus": {
            "qtd": len(nao_encontradas),
            "valor_indicado": round(sum(p.valor_indicado or 0 for p in nao_encontradas), 2),
        },
        "exercicios_acompanhados": fed.exercicios_acompanhados(),
        "fora_periodo": await _fora_do_periodo(db, mid),
        "desconsideradas": {
            "qtd": len(fora),
            "valor_indicado": sum(d["valor_indicado"] for d in desconsideradas.values()),
            "por_fase": list(desconsideradas.values()),
        },
        "perc_empenhado": round(100 * total_empenhado / total_indicado, 1) if total_indicado else 0,
        "perc_pago": round(100 * total_pago / total_indicado, 1) if total_indicado else 0,
        "perc_executado": round(100 * total_executado / pago_acumulado, 1) if pago_acumulado else 0,
        "filtro": {"ano": exercicio, "mes": mes, "criterio": "pagamento" if mes else ("exercicio" if exercicio else None),
                   "sem_data_pagamento": sem_data_pagamento},
        "anos_disponiveis": await _anos_disponiveis(db, mid),
        "por_situacao": [{"situacao": k, "qtd": v} for k, v in por_situacao.items()],
        "por_programa": [{"programa": k, "valor": v} for k, v in sorted(por_programa.items(), key=lambda x: -x[1])[:10]],
        "por_componente": [{"componente": k, "valor": v} for k, v in por_componente.items()],
        "por_tipo_emenda": [{"tipo": k, "valor": v} for k, v in por_tipo.items()],
        "esfera": fed.ESFERA_FEDERAL,
        "por_modalidade": _resumo_modalidades(por_modalidade),
        "por_fase": [
            {"fase": k, "rotulo": r, "qtd": por_fase.get(k, 0)} for k, r in fed.FASES.items()
            if k not in FASES_DESCONSIDERADAS
        ] + ([{"fase": "nao_identificada", "rotulo": "Não identificada", "qtd": por_fase["nao_identificada"]}]
             if por_fase.get("nao_identificada") else []),
        "alertas_abertos": alertas_abertos,
        "alertas_criticos": alertas_criticos,
        "atualizado_em": datetime.utcnow().isoformat(),
    }


async def _fora_do_periodo(db, mid: int) -> dict:
    """Propostas de exercícios não acompanhados (ficam fora de todos os totais)."""
    linhas = (await db.execute(select(PropostaInvestSUS.exercicio, func.count(PropostaInvestSUS.id),
                                      func.coalesce(func.sum(PropostaInvestSUS.valor_indicado), 0.0))
                               .where(PropostaInvestSUS.municipio_id == mid, _filtro_escopo(),
                                      PropostaInvestSUS.exercicio.is_not(None),
                                      PropostaInvestSUS.exercicio.not_in(fed.exercicios_acompanhados()))
                               .group_by(PropostaInvestSUS.exercicio))).all()
    return {"qtd": sum(q for _, q, _ in linhas), "valor_indicado": round(sum(float(v) for *_, v in linhas), 2),
            "exercicios": sorted(a for a, _, _ in linhas)}


async def _anos_disponiveis(db, mid: int) -> list[int]:
    """Exercícios acompanhados com propostas ou repasses — opções do filtro de ano."""
    exercicios = (await db.execute(select(PropostaInvestSUS.exercicio).distinct().where(
        PropostaInvestSUS.municipio_id == mid, PropostaInvestSUS.exercicio.is_not(None)))).scalars().all()
    datas = (await db.execute(select(PagamentoInvestSUS.data_pagamento).distinct()
             .join(PropostaInvestSUS, PropostaInvestSUS.id == PagamentoInvestSUS.proposta_id)
             .where(PropostaInvestSUS.municipio_id == mid, PagamentoInvestSUS.data_pagamento.is_not(None))
             )).scalars().all()
    acompanhados = set(fed.exercicios_acompanhados())
    return sorted(({int(a) for a in exercicios} | {d.year for d in datas}) & acompanhados, reverse=True)


# ── Propostas CRUD ────────────────────────────────────────────────────────────

@router.get("/propostas")
async def listar_propostas(
    db: DbDep,
    user: UserDep,
    situacao: str = Query(None),
    exercicio: int = Query(None),
    busca: str = Query(None),
    modalidade: str = Query(None, description="rp6 | rp7 | rp8 | programa | a_classificar"),
    fase: str = Query(None, description="cadastrada, enviada, em_analise, em_diligencia, em_reanalise, "
                                        "aprovada, rejeitada, empenhada, paga, em_execucao, concluida…"),
    pagina: int = Query(1, ge=1),
    tamanho: int = Query(50, ge=1, le=200),
    tipo_recurso: str = Query(None, description="pap | mac | programa | coletivas | rp6 | rp7 | rp8 | programa_outros"),
):
    mid = _municipio_id(user)
    tipo_recurso = _tipo_recurso(tipo_recurso)
    stmt = (
        select(PropostaInvestSUS)
        .options(
            selectinload(PropostaInvestSUS.parlamentar),
            selectinload(PropostaInvestSUS.programa),
            selectinload(PropostaInvestSUS.alertas_investsus),
        )
        .where(PropostaInvestSUS.municipio_id == mid, _filtro_escopo(), _filtro_visivel())
    )
    stmt = _filtrar_modalidade_fase(stmt, modalidade, fase)
    if situacao:
        stmt = stmt.where(PropostaInvestSUS.situacao_normalizada == situacao)
    if exercicio:
        stmt = stmt.where(PropostaInvestSUS.exercicio == exercicio)
    if busca:
        like = f"%{busca}%"
        stmt = stmt.where(
            or_(
                PropostaInvestSUS.numero_proposta.ilike(like),
                PropostaInvestSUS.numero_emenda.ilike(like),
                PropostaInvestSUS.objeto.ilike(like),
                PropostaInvestSUS.entidade_nome.ilike(like),
            )
        )

    stmt = stmt.order_by(PropostaInvestSUS.exercicio.desc(), PropostaInvestSUS.id.desc())
    if tipo_recurso:
        # MAC/PAP depende do tipo oficial gravado no payload: filtra em Python e pagina depois
        todas = _do_tipo((await db.execute(stmt)).scalars().all(), tipo_recurso)
        total = len(todas)
        props = todas[(pagina - 1) * tamanho: pagina * tamanho]
    else:
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = (await db.execute(count_stmt)).scalar() or 0
        stmt = stmt.offset((pagina - 1) * tamanho).limit(tamanho)
        props = (await db.execute(stmt)).scalars().all()

    return {
        "total": total,
        "pagina": pagina,
        "tamanho": tamanho,
        "propostas": [_prop_dict(p) for p in props],
    }


@router.post("/propostas", status_code=201)
async def criar_proposta(body: PropostaCreate, db: DbDep, user: UserDep):
    mid = _municipio_id(user)
    # Verificar duplicidade
    existe = await db.execute(
        select(PropostaInvestSUS).where(
            and_(
                PropostaInvestSUS.municipio_id == mid,
                PropostaInvestSUS.numero_proposta == body.numero_proposta,
            )
        )
    )
    if existe.scalar_one_or_none():
        raise HTTPException(409, f"Proposta {body.numero_proposta} já cadastrada para este município.")
    if not fed.esfera_habilitada(body.esfera):
        raise HTTPException(422, "Somente recursos federais nesta etapa — emendas estaduais estão fora do escopo.")
    if body.prioridade not in (None, "", "baixa", "media", "alta"):
        raise HTTPException(422, "Prioridade inválida (use baixa, media ou alta).")

    data = body.model_dump()
    modalidade = _modalidade_valida(body.modalidade) or fed.modalidade_de_tipo_emenda(body.tipo_emenda) \
        or fed.MODALIDADE_A_CLASSIFICAR
    data["modalidade"] = modalidade
    data["esfera"] = fed.ESFERA_FEDERAL
    try:
        data["tipo_emenda"] = TipoEmenda(fed.tipo_emenda_de_modalidade(modalidade)
                                         if modalidade in fed.MODALIDADES else body.tipo_emenda)
    except ValueError:
        data["tipo_emenda"] = TipoEmenda.OUTRO
    try:
        data["situacao_normalizada"] = SituacaoNormalizada(body.situacao_normalizada)
    except ValueError:
        raise HTTPException(422, f"Situação inválida: {body.situacao_normalizada}")
    for campo_data in ("portaria_data", "empenho_data", "prazo_vigencia"):
        val = data.get(campo_data)
        if val:
            try:
                data[campo_data] = date.fromisoformat(val)
            except Exception:
                data[campo_data] = None

    prop = PropostaInvestSUS(
        **{k: v for k, v in data.items() if hasattr(PropostaInvestSUS, k)},
        municipio_id=mid,
        criado_por=user.nome,
        atualizado_por=user.nome,
    )
    db.add(prop)
    await db.flush()

    hist = HistoricoSituacao(
        proposta_id=prop.id,
        situacao_nova=prop.situacao_original or prop.situacao_normalizada.value,
        situacao_norm_nova=prop.situacao_normalizada.value,
        usuario=user.nome,
        origem="manual",
        observacao="Proposta cadastrada",
    )
    db.add(hist)
    await db.commit()
    await db.refresh(prop)
    return {"id": prop.id, "numero_proposta": prop.numero_proposta}


@router.get("/propostas/{proposta_id}")
async def detalhe_proposta(proposta_id: int, db: DbDep, user: UserDep):
    mid = _municipio_id(user)
    stmt = (
        select(PropostaInvestSUS)
        .options(
            selectinload(PropostaInvestSUS.parlamentar),
            selectinload(PropostaInvestSUS.programa),
            selectinload(PropostaInvestSUS.historico),
            selectinload(PropostaInvestSUS.unidades),
            selectinload(PropostaInvestSUS.planos_trabalho).selectinload(PlanoTrabalho.acoes),
            selectinload(PropostaInvestSUS.planos_trabalho).selectinload(PlanoTrabalho.unidade),
            selectinload(PropostaInvestSUS.naturezas_despesa),
            selectinload(PropostaInvestSUS.pareceres),
            selectinload(PropostaInvestSUS.pagamentos_investsus),
            selectinload(PropostaInvestSUS.alertas_investsus),
            selectinload(PropostaInvestSUS.documentos_investsus),
            selectinload(PropostaInvestSUS.atualizacoes),
        )
        .where(
            and_(PropostaInvestSUS.id == proposta_id, PropostaInvestSUS.municipio_id == mid)
        )
    )
    result = await db.execute(stmt)
    prop = result.scalar_one_or_none()
    if not prop:
        raise HTTPException(404, "Proposta não encontrada")

    d = _prop_dict(prop)
    d["historico"] = [
        {
            "id": h.id, "situacao_anterior": h.situacao_anterior,
            "situacao_nova": h.situacao_nova, "situacao_norm_anterior": h.situacao_norm_anterior,
            "situacao_norm_nova": h.situacao_norm_nova,
            "data_evento": h.data_evento.isoformat(), "usuario": h.usuario,
            "origem": h.origem, "observacao": h.observacao,
        }
        for h in prop.historico
    ]
    d["unidades"] = [
        {
            "id": u.id, "cnes": u.cnes, "nome_estabelecimento": u.nome_estabelecimento,
            "municipio": u.municipio, "tipo_estabelecimento": u.tipo_estabelecimento,
            "esfera_gestao": u.esfera_gestao, "situacao_cnes": u.situacao_cnes,
            "valor_destinado": u.valor_destinado, "objeto_destinado": u.objeto_destinado,
        }
        for u in prop.unidades
    ]
    d["planos_trabalho"] = [
        {
            "id": pt.id, "versao": pt.versao, "valor_indicado": pt.valor_indicado,
            "objeto": pt.objeto, "situacao": pt.situacao, "justificativa": pt.justificativa,
            "id_externo": pt.id_externo,
            "unidade": ({"cnes": pt.unidade.cnes, "nome": pt.unidade.nome_estabelecimento}
                        if pt.unidade else None),
            "payload_original": pt.payload_original,
            "data_elaboracao": str(pt.data_elaboracao) if pt.data_elaboracao else None,
            "data_envio": str(pt.data_envio) if pt.data_envio else None,
            "data_aprovacao": str(pt.data_aprovacao) if pt.data_aprovacao else None,
            "responsavel": pt.responsavel,
            "acoes": [
                {
                    "id": a.id, "categoria": a.categoria, "descricao": a.descricao,
                    "tipo": a.tipo, "meta_quantitativa": a.meta_quantitativa,
                    "unidade_medida": a.unidade_medida, "valor": a.valor,
                    "situacao_execucao": a.situacao_execucao,
                    "resultado_alcancado": a.resultado_alcancado,
                    "caminho": a.meta_qualitativa if a.id_externo else None,
                }
                for a in pt.acoes
            ],
        }
        for pt in prop.planos_trabalho
    ]
    d["naturezas_despesa"] = [
        {
            "id": nd.id, "codigo": nd.codigo, "descricao": nd.descricao,
            "categoria_economica": nd.categoria_economica, "grupo": nd.grupo,
            "valor_previsto": nd.valor_previsto, "valor_contratado": nd.valor_contratado,
            "valor_empenhado_municipio": nd.valor_empenhado_municipio,
            "valor_liquidado": nd.valor_liquidado, "valor_pago": nd.valor_pago,
            "saldo": nd.saldo,
        }
        for nd in prop.naturezas_despesa
    ]
    d["pareceres"] = [
        {
            "id": pa.id, "area_responsavel": pa.area_responsavel, "sigla_area": pa.sigla_area,
            "data_parecer": str(pa.data_parecer) if pa.data_parecer else None,
            "tipo": pa.tipo.value if pa.tipo else None,
            "resultado": pa.resultado.value if pa.resultado else None,
            "texto": pa.texto, "numero_parecer": pa.numero_parecer,
            "eh_diligencia": pa.eh_diligencia,
            "prazo_resposta": str(pa.prazo_resposta) if pa.prazo_resposta else None,
            "data_resposta": str(pa.data_resposta) if pa.data_resposta else None,
            "situacao_resposta": pa.situacao_resposta,
            "resposta_texto": pa.resposta_texto,
            "respondido_por": pa.respondido_por,
            "criado_em": pa.criado_em.isoformat(),
        }
        for pa in prop.pareceres
    ]
    d["pagamentos"] = [
        {
            "id": pg.id, "ordem_bancaria": pg.ordem_bancaria,
            "data_pagamento": str(pg.data_pagamento) if pg.data_pagamento else None,
            "valor": pg.valor, "parcela": pg.parcela,
            "conta_bancaria": pg.conta_bancaria, "situacao": pg.situacao,
            "numero_processo": pg.numero_processo, "fonte_oficial": pg.fonte_oficial,
        }
        for pg in prop.pagamentos_investsus
    ]
    d["alertas"] = [
        {
            "id": al.id, "tipo_alerta": al.tipo_alerta,
            "nivel": al.nivel.value if al.nivel else None,
            "titulo": al.titulo, "descricao": al.descricao,
            "providencia": al.providencia,
            "prazo": str(al.prazo) if al.prazo else None,
            "responsavel": al.responsavel, "resolvido": al.resolvido,
            "criado_em": al.criado_em.isoformat(),
        }
        for al in prop.alertas_investsus
    ]
    d["documentos"] = [
        {
            "id": dc.id, "nome": dc.nome, "tipo": dc.tipo,
            "enviado_por": dc.enviado_por, "criado_em": dc.criado_em.isoformat(),
        }
        for dc in prop.documentos_investsus
    ]
    d["atualizacoes"] = [
        {
            "id": at.id, "data_consulta": str(at.data_consulta),
            "situacao_encontrada": at.situacao_encontrada,
            "situacao_anterior": at.situacao_anterior,
            "observacoes": at.observacoes, "responsavel": at.responsavel,
            "origem": at.origem.value if at.origem else "manual",
            "criado_em": at.criado_em.isoformat(),
        }
        for at in prop.atualizacoes
    ]
    # Verificações de consistência
    d["verificacoes"] = _verificar_consistencia(prop)

    return d


def _brl_txt(v: float) -> str:
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _verificar_consistencia(p: PropostaInvestSUS) -> list[dict]:
    issues = []
    va = fed.situacao_valor_aprovado(p)
    if va["texto"] and va["valor_gravado"] > 0:
        issues.append({"tipo": "valor_aprovado", "nivel": "atencao",
                       "msg": (f"O registro trazia {_brl_txt(va['valor_gravado'])} como aprovado, mas a situação oficial "
                               f"é “{p.situacao_original or '—'}”. Esse é o valor indicado; só vira aprovado "
                               "quando o InvestSUS informar a aprovação.")})
    aprovado = fed.valor_aprovado_efetivo(p)
    # DigiSUS
    if not p.digisus_diretriz:
        issues.append({"tipo": "digisus", "nivel": "atencao", "msg": "Sem vinculação à diretriz do DigiSUS/PAS"})
    # Unidades vs total
    if p.unidades:
        total_u = sum(u.valor_destinado for u in p.unidades)
        if aprovado > 0 and abs(total_u - aprovado) > 1:
            issues.append({"tipo": "valores", "nivel": "atencao",
                           "msg": f"Soma das unidades (R$ {total_u:,.2f}) difere do valor aprovado (R$ {aprovado:,.2f})"})
    # Naturezas vs aprovado
    if p.naturezas_despesa:
        total_nd = sum(nd.valor_previsto for nd in p.naturezas_despesa)
        if aprovado > 0 and abs(total_nd - aprovado) > 1:
            issues.append({"tipo": "valores", "nivel": "atencao",
                           "msg": f"Soma das naturezas de despesa difere do valor aprovado"})
    return issues


@router.put("/propostas/{proposta_id}")
async def atualizar_proposta(proposta_id: int, body: PropostaUpdate, db: DbDep, user: UserDep):
    mid = _municipio_id(user)
    result = await db.execute(
        select(PropostaInvestSUS).where(
            and_(PropostaInvestSUS.id == proposta_id, PropostaInvestSUS.municipio_id == mid)
        )
    )
    prop = result.scalar_one_or_none()
    if not prop:
        raise HTTPException(404, "Proposta não encontrada")

    sit_anterior = prop.situacao_normalizada.value if prop.situacao_normalizada else None
    dados = body.model_dump(exclude_unset=True)

    for campo_data in ("portaria_data", "empenho_data", "prazo_vigencia", "digisus_verificado_em"):
        if campo_data in dados and dados[campo_data]:
            try:
                dados[campo_data] = date.fromisoformat(dados[campo_data])
            except Exception:
                dados[campo_data] = None

    sit_nova = dados.get("situacao_normalizada")
    if sit_nova:
        try:
            dados["situacao_normalizada"] = SituacaoNormalizada(sit_nova)
        except ValueError:
            raise HTTPException(422, f"Situação inválida: {sit_nova}")
    if "modalidade" in dados:
        modalidade = _modalidade_valida(dados["modalidade"]) or fed.MODALIDADE_A_CLASSIFICAR
        dados["modalidade"] = modalidade
        if modalidade in fed.MODALIDADES:
            prop.tipo_emenda = TipoEmenda(fed.tipo_emenda_de_modalidade(modalidade))
    if dados.get("prioridade") not in (None, "", "baixa", "media", "alta"):
        raise HTTPException(422, "Prioridade inválida (use baixa, media ou alta).")
    for k, v in dados.items():
        setattr(prop, k, v)
    prop.atualizado_por = user.nome

    if sit_nova and sit_nova != sit_anterior:
        hist = HistoricoSituacao(
            proposta_id=prop.id,
            situacao_anterior=sit_anterior,
            situacao_nova=sit_nova,
            situacao_norm_anterior=sit_anterior,
            situacao_norm_nova=sit_nova,
            usuario=user.nome,
            origem="manual",
        )
        db.add(hist)

    await db.commit()
    return {"ok": True}


# ── Pareceres ─────────────────────────────────────────────────────────────────

@router.post("/propostas/{proposta_id}/pareceres", status_code=201)
async def adicionar_parecer(proposta_id: int, body: PareceCreate, db: DbDep, user: UserDep):
    mid = _municipio_id(user)
    r = await db.execute(
        select(PropostaInvestSUS).where(
            and_(PropostaInvestSUS.id == proposta_id, PropostaInvestSUS.municipio_id == mid)
        )
    )
    prop = r.scalar_one_or_none()
    if not prop:
        raise HTTPException(404, "Proposta não encontrada")

    dados = body.model_dump()
    for campo_data in ("data_parecer", "prazo_resposta"):
        if dados.get(campo_data):
            try:
                dados[campo_data] = date.fromisoformat(dados[campo_data])
            except Exception:
                dados[campo_data] = None

    pa = Parecer(proposta_id=proposta_id, **dados)
    db.add(pa)

    # Atualizar situação se diligência
    if body.eh_diligencia:
        prop.situacao_normalizada = SituacaoNormalizada.EM_DILIGENCIA
        db.add(HistoricoSituacao(
            proposta_id=prop.id,
            situacao_anterior=prop.situacao_original,
            situacao_nova="Em diligência",
            situacao_norm_nova=SituacaoNormalizada.EM_DILIGENCIA.value,
            usuario=user.nome, origem="manual",
        ))
    elif body.resultado == "favoravel":
        prop.situacao_normalizada = SituacaoNormalizada.APROVADA
        db.add(HistoricoSituacao(
            proposta_id=prop.id,
            situacao_nova="Aprovada — parecer favorável",
            situacao_norm_nova=SituacaoNormalizada.APROVADA.value,
            usuario=user.nome, origem="manual",
        ))

    await db.commit()
    return {"id": pa.id}


@router.post("/propostas/{proposta_id}/pareceres/{parecer_id}/resposta")
async def responder_diligencia(proposta_id: int, parecer_id: int, body: RespostaDiligencia,
                               db: DbDep, user: UserDep):
    """Registra a resposta do município a uma diligência (registro interno). A situação
    OFICIAL não é alterada aqui — ela muda quando a fonte federal registrar a reanálise."""
    mid = _municipio_id(user)
    pa = (await db.execute(
        select(Parecer).join(PropostaInvestSUS, Parecer.proposta_id == PropostaInvestSUS.id).where(
            Parecer.id == parecer_id, Parecer.proposta_id == proposta_id, PropostaInvestSUS.municipio_id == mid,
        )
    )).scalar_one_or_none()
    if not pa:
        raise HTTPException(404, "Parecer não encontrado")
    if not pa.eh_diligencia:
        raise HTTPException(422, "Este parecer não é uma diligência.")
    try:
        pa.data_resposta = date.fromisoformat(body.data_resposta)
    except ValueError:
        raise HTTPException(422, "data_resposta inválida (use AAAA-MM-DD).")
    pa.resposta_texto = body.resposta_texto
    pa.situacao_resposta = body.situacao_resposta
    pa.respondido_por = user.nome
    db.add(HistoricoSituacao(
        proposta_id=proposta_id,
        situacao_nova="Resposta à diligência registrada",
        usuario=user.nome, origem="manual",
        observacao=(body.resposta_texto or "")[:2000] or None,
    ))
    # alertas de diligência desta proposta deixam de estar pendentes
    abertos = (await db.execute(select(AlertaInvestSUS).where(
        AlertaInvestSUS.proposta_id == proposta_id,
        AlertaInvestSUS.resolvido == False,  # noqa: E712
        AlertaInvestSUS.tipo_alerta.in_(["mudanca_fase_em_diligencia", "prazo_diligencia"]),
    ))).scalars().all()
    for al in abertos:
        al.resolvido, al.resolvido_em, al.resolvido_por = True, datetime.utcnow(), user.nome
    await db.commit()
    return {"ok": True, "alertas_resolvidos": len(abertos)}


@router.get("/escopo")
async def escopo_investsus(db: DbDep, user: UserDep):
    """Escopo vigente do INVESTSUS 360: esfera, modalidades, fases e fontes habilitadas,
    e os dados do Fundo do município da sessão usados na captura pelo navegador."""
    from tenancy.credenciais import configurado
    fundo = await _dados_fundo(db, _municipio_id(user))
    ibge = fundo["ibge"] or ""
    return {
        "fundo": {"cnpj": fundo["cnpj"], "cnpj_formatado": _formatar_cnpj(fundo["cnpj"]) if len(fundo["cnpj"]) == 14 else None,
                  "nome": fundo["nome"], "uf": fundo["uf"], "ibge": ibge,
                  # cabeçalho de contexto do InvestSUS: código UF / IBGE 6 dígitos / CNPJ
                  "contexto_investsus": f"{ibge[:2]}/{ibge[:6]}/{fundo['cnpj']}" if len(ibge) == 7 else None},
        "esferas_habilitadas": sorted(fed.ESFERAS_HABILITADAS),
        "modalidades": [{"codigo": k, **v} for k, v in fed.MODALIDADES.items()],
        "fases": [{"codigo": k, "rotulo": v} for k, v in fed.FASES.items()],
        "fontes": [{"codigo": f.codigo, "nome": f.nome, "esfera": f.esfera, "descricao": f.descricao}
                   for f in fed.fontes_habilitadas()],
        "investsus_configurado": configurado("INVESTSUS"),
        "fora_do_escopo": "Emendas parlamentares estaduais e recursos do orçamento estadual "
                          "não são captados nesta etapa.",
    }


# ── Pagamentos ────────────────────────────────────────────────────────────────

@router.post("/propostas/{proposta_id}/pagamentos", status_code=201)
async def adicionar_pagamento(proposta_id: int, body: PagamentoCreate, db: DbDep, user: UserDep):
    mid = _municipio_id(user)
    r = await db.execute(
        select(PropostaInvestSUS).where(
            and_(PropostaInvestSUS.id == proposta_id, PropostaInvestSUS.municipio_id == mid)
        )
    )
    prop = r.scalar_one_or_none()
    if not prop:
        raise HTTPException(404)

    dados = body.model_dump()
    if dados.get("data_pagamento"):
        try:
            dados["data_pagamento"] = date.fromisoformat(dados["data_pagamento"])
        except Exception:
            dados["data_pagamento"] = None

    pg = PagamentoInvestSUS(proposta_id=proposta_id, **dados)
    db.add(pg)

    # Atualizar valor_pago da proposta
    prop.valor_pago = prop.valor_pago + body.valor
    prop.atualizado_por = user.nome

    await db.commit()
    return {"id": pg.id, "novo_valor_pago": prop.valor_pago}


# ── Atualização manual InvestSUS ─────────────────────────────────────────────

@router.post("/propostas/{proposta_id}/atualizacoes", status_code=201)
async def registrar_atualizacao(proposta_id: int, body: AtualizacaoCreate, db: DbDep, user: UserDep):
    mid = _municipio_id(user)
    r = await db.execute(
        select(PropostaInvestSUS).where(
            and_(PropostaInvestSUS.id == proposta_id, PropostaInvestSUS.municipio_id == mid)
        )
    )
    prop = r.scalar_one_or_none()
    if not prop:
        raise HTTPException(404)

    at = AtualizacaoManual(
        proposta_id=proposta_id,
        data_consulta=date.fromisoformat(body.data_consulta),
        situacao_anterior=prop.situacao_original,
        situacao_encontrada=body.situacao_encontrada,
        observacoes=body.observacoes,
        responsavel=user.nome,
        origem=body.origem,
    )
    db.add(at)

    prop.ultima_consulta_investsus = date.fromisoformat(body.data_consulta)
    prop.atualizado_por = user.nome

    if body.situacao_encontrada and body.situacao_encontrada != prop.situacao_original:
        db.add(HistoricoSituacao(
            proposta_id=prop.id,
            situacao_anterior=prop.situacao_original,
            situacao_nova=body.situacao_encontrada,
            usuario=user.nome,
            origem="manual",
            observacao=body.observacoes,
        ))
        prop.situacao_original = body.situacao_encontrada

    await db.commit()
    return {"id": at.id}


# ── Unidades beneficiadas ─────────────────────────────────────────────────────

@router.post("/propostas/{proposta_id}/unidades", status_code=201)
async def adicionar_unidade(proposta_id: int, body: UnidadeCreate, db: DbDep, user: UserDep):
    mid = _municipio_id(user)
    r = await db.execute(
        select(PropostaInvestSUS).where(
            and_(PropostaInvestSUS.id == proposta_id, PropostaInvestSUS.municipio_id == mid)
        )
    )
    if not r.scalar_one_or_none():
        raise HTTPException(404)
    u = UnidadeBeneficiada(proposta_id=proposta_id, **body.model_dump())
    db.add(u)
    await db.commit()
    return {"id": u.id}


# ── Naturezas de despesa ──────────────────────────────────────────────────────

@router.post("/propostas/{proposta_id}/naturezas", status_code=201)
async def adicionar_natureza(proposta_id: int, body: NaturezaCreate, db: DbDep, user: UserDep):
    mid = _municipio_id(user)
    r = await db.execute(
        select(PropostaInvestSUS).where(
            and_(PropostaInvestSUS.id == proposta_id, PropostaInvestSUS.municipio_id == mid)
        )
    )
    if not r.scalar_one_or_none():
        raise HTTPException(404)
    nd = NaturezaDespesa(proposta_id=proposta_id, **body.model_dump())
    db.add(nd)
    await db.commit()
    return {"id": nd.id}


# ── Alertas InvestSUS ─────────────────────────────────────────────────────────

@router.get("/alertas")
async def listar_alertas(
    db: DbDep,
    user: UserDep,
    apenas_abertos: bool = Query(True),
    nivel: str = Query(None),
):
    mid = _municipio_id(user)
    stmt = (
        select(AlertaInvestSUS)
        .where(AlertaInvestSUS.municipio_id == mid, AlertaInvestSUS.proposta_id.in_(_ids_no_periodo(mid)))
        .order_by(AlertaInvestSUS.criado_em.desc())
    )
    if apenas_abertos:
        stmt = stmt.where(AlertaInvestSUS.resolvido == False)
    if nivel:
        stmt = stmt.where(AlertaInvestSUS.nivel == nivel)

    result = await db.execute(stmt)
    alertas = result.scalars().all()
    return [
        {
            "id": al.id, "proposta_id": al.proposta_id,
            "tipo_alerta": al.tipo_alerta, "nivel": al.nivel.value,
            "titulo": al.titulo, "descricao": al.descricao,
            "providencia": al.providencia,
            "prazo": str(al.prazo) if al.prazo else None,
            "responsavel": al.responsavel, "resolvido": al.resolvido,
            "criado_em": al.criado_em.isoformat(),
        }
        for al in alertas
    ]


@router.post("/alertas/{alerta_id}/resolver")
async def resolver_alerta(alerta_id: int, body: AlertaResolverBody, db: DbDep, user: UserDep):
    r = await db.execute(select(AlertaInvestSUS).where(
        and_(AlertaInvestSUS.id == alerta_id, AlertaInvestSUS.municipio_id == _municipio_id(user))))
    al = r.scalar_one_or_none()
    if not al:
        raise HTTPException(404)
    al.resolvido = True
    al.resolvido_em = datetime.utcnow()
    al.resolvido_por = user.nome
    await db.commit()
    return {"ok": True}


# ── Parlamentares ─────────────────────────────────────────────────────────────

@router.get("/parlamentares")
async def listar_parlamentares(db: DbDep, user: UserDep):
    """Parlamentares com as propostas deste município (valor em um único estágio por proposta;
    canceladas e rejeitadas não somam)."""
    from services.investsus_tetos import valor_comprometido
    mid = _municipio_id(user)
    r = await db.execute(select(Parlamentar).where(Parlamentar.ativo == True).order_by(Parlamentar.nome))
    props = (await db.execute(select(PropostaInvestSUS).where(
        PropostaInvestSUS.municipio_id == mid, PropostaInvestSUS.parlamentar_id.is_not(None),
        _filtro_escopo(), _filtro_visivel()))).scalars().all()
    por_parl: dict[int, dict] = {}
    for p in props:
        sit = getattr(p.situacao_normalizada, "value", p.situacao_normalizada) or ""
        g = por_parl.setdefault(p.parlamentar_id, {"qtd_propostas": 0, "valor": 0.0, "exercicios": set()})
        g["qtd_propostas"] += 1
        if p.exercicio:
            g["exercicios"].add(p.exercicio)
        if fed.fase_de(sit) not in ("cancelada", "rejeitada"):
            g["valor"] += valor_comprometido(p)[0]
    saida = []
    for p in r.scalars().all():
        g = por_parl.get(p.id) or {"qtd_propostas": 0, "valor": 0.0, "exercicios": set()}
        saida.append({"id": p.id, "nome": p.nome, "partido": p.partido, "uf": p.uf, "cargo": p.cargo,
                      "qtd_propostas": g["qtd_propostas"], "valor": round(g["valor"], 2),
                      "exercicios": sorted(g["exercicios"])})
    return saida


@router.post("/parlamentares/atualizar")
async def atualizar_parlamentares(db: DbDep, user: UserDep):
    """Completa partido/UF/cargo pelas APIs de dados abertos da Câmara e do Senado."""
    from services import investsus_parlamentares as parl_svc
    _pode_sincronizar(user)
    lista, erros = await parl_svc.carregar_parlamentares()
    if not lista:
        raise HTTPException(502, "Câmara e Senado não responderam: " + "; ".join(erros))
    parls = (await db.execute(select(Parlamentar).where(Parlamentar.ativo == True))).scalars().all()
    resumo = parl_svc.aplicar(parls, lista)
    await db.commit()
    return {"ok": True, **resumo, "avisos": erros,
            "fontes": [parl_svc.FONTE_CAMARA, parl_svc.FONTE_SENADO]}


@router.post("/parlamentares", status_code=201)
async def criar_parlamentar(body: dict = Body(...), db: DbDep = None, user: UserDep = None):
    p = Parlamentar(**{k: v for k, v in body.items() if hasattr(Parlamentar, k)})
    db.add(p)
    await db.commit()
    return {"id": p.id}


# ── Programas ─────────────────────────────────────────────────────────────────

@router.get("/programas")
async def listar_programas(db: DbDep, user: UserDep):
    r = await db.execute(select(ProgramaInvestSUS).where(ProgramaInvestSUS.ativo == True).order_by(ProgramaInvestSUS.nome))
    return [{"id": p.id, "nome": p.nome, "codigo": p.codigo, "bloco": p.bloco, "tipo_financiamento": p.tipo_financiamento} for p in r.scalars().all()]


@router.post("/programas", status_code=201)
async def criar_programa(body: dict = Body(...), db: DbDep = None, user: UserDep = None):
    p = ProgramaInvestSUS(**{k: v for k, v in body.items() if hasattr(ProgramaInvestSUS, k)})
    db.add(p)
    await db.commit()
    return {"id": p.id}


# ── Importação assistida ──────────────────────────────────────────────────────

@router.post("/importar/preview")
async def importar_preview(
    payload: list[dict] = Body(...),
    db: DbDep = None,
    user: UserDep = None,
):
    """Recebe lista de dicts (CSV parse no frontend), retorna preview com validações."""
    mid = _municipio_id(user)
    preview = []
    for row in payload[:200]:  # limita preview a 200 linhas
        numero = row.get("numero_proposta") or row.get("PROPOSTA") or row.get("Proposta") or ""
        # Verificar se já existe
        existe = None
        if numero:
            r = await db.execute(
                select(PropostaInvestSUS.id).where(
                    and_(
                        PropostaInvestSUS.municipio_id == mid,
                        PropostaInvestSUS.numero_proposta == numero,
                    )
                )
            )
            existe = r.scalar_one_or_none()

        preview.append({
            "numero_proposta": numero,
            "objeto": row.get("objeto") or row.get("OBJETO") or row.get("Objeto") or "",
            "valor_indicado": _parse_float(row.get("valor_indicado") or row.get("VALOR") or 0),
            "situacao_original": row.get("situacao") or row.get("SITUACAO") or row.get("Situação") or "",
            "ja_existe": bool(existe),
            "proposta_id_existente": existe,
            "_row_original": row,
        })
    return {"total": len(preview), "preview": preview}


@router.post("/importar/confirmar")
async def importar_confirmar(
    payload: list[dict] = Body(...),
    db: DbDep = None,
    user: UserDep = None,
):
    """Importa registros confirmados pelo usuário."""
    mid = _municipio_id(user)
    criados = 0
    atualizados = 0
    erros = []

    for row in payload:
        try:
            numero = row.get("numero_proposta", "")
            if not numero:
                continue

            r = await db.execute(
                select(PropostaInvestSUS).where(
                    and_(PropostaInvestSUS.municipio_id == mid, PropostaInvestSUS.numero_proposta == numero)
                )
            )
            prop = r.scalar_one_or_none()

            if prop and not row.get("sobrescrever", False):
                continue  # pula se já existe e não foi marcado para sobrescrever

            textos = [row.get("modalidade"), row.get("tipo_emenda"), row.get("tipo_recurso"),
                      row.get("objeto"), row.get("parlamentar")]
            if fed.classificar_esfera(*textos) != fed.ESFERA_FEDERAL:
                erros.append({"numero": numero, "erro": "Fora do escopo: recurso estadual não é importado nesta etapa."})
                continue
            modalidade = (row.get("modalidade") if row.get("modalidade") in fed.MODALIDADES_VALIDAS
                          else fed.classificar_modalidade(*textos[:3]))
            if not modalidade and prop:
                modalidade = prop.modalidade
            modalidade = modalidade or fed.MODALIDADE_A_CLASSIFICAR

            campos = {
                "numero_proposta": numero,
                "objeto": row.get("objeto") or "",
                "valor_indicado": _parse_float(row.get("valor_indicado", 0)),
                "valor_aprovado": _parse_float(row.get("valor_aprovado", 0)),
                "valor_empenhado": _parse_float(row.get("valor_empenhado", 0)),
                "valor_pago": _parse_float(row.get("valor_pago", 0)),
                "situacao_original": row.get("situacao_original") or "",
                "entidade_nome": row.get("entidade_nome") or "",
                "exercicio": _parse_int(row.get("exercicio")),
                "numero_emenda": row.get("numero_emenda"),
                "fonte_dado": "importacao_csv",
                "esfera": fed.ESFERA_FEDERAL,
                "modalidade": modalidade,
                "tipo_emenda": TipoEmenda(fed.tipo_emenda_de_modalidade(modalidade)),
            }
            sit_val = fed.classificar_situacao(campos["situacao_original"])
            if sit_val:
                campos["situacao_normalizada"] = SituacaoNormalizada(sit_val)

            if prop:
                for k, v in campos.items():
                    if v is not None:
                        setattr(prop, k, v)
                prop.atualizado_por = user.nome
                atualizados += 1
            else:
                prop = PropostaInvestSUS(municipio_id=mid, criado_por=user.nome, atualizado_por=user.nome, **campos)
                db.add(prop)
                await db.flush()
                db.add(HistoricoSituacao(
                    proposta_id=prop.id, situacao_nova=campos["situacao_original"] or "importada",
                    usuario=user.nome, origem="importacao_csv",
                ))
                criados += 1
        except Exception as e:
            erros.append({"numero": row.get("numero_proposta"), "erro": str(e)})

    await db.commit()
    return {"criados": criados, "atualizados": atualizados, "erros": erros}


# ── Plano de Trabalho ─────────────────────────────────────────────────────────

class PlanoCreate(BaseModel):
    versao: str | None = "1"
    objeto: str | None = None
    valor_indicado: float = 0.0
    data_elaboracao: str | None = None
    data_envio: str | None = None
    data_aprovacao: str | None = None
    responsavel: str | None = None
    situacao: str | None = "elaboracao"
    observacoes: str | None = None


class AcaoCreate(BaseModel):
    categoria: str | None = None
    descricao: str | None = None
    tipo: str | None = None
    meta_quantitativa: float | None = None
    unidade_medida: str | None = None
    valor: float = 0.0
    situacao_execucao: str | None = "nao_iniciada"


@router.post("/propostas/{proposta_id}/planos", status_code=201)
async def adicionar_plano(proposta_id: int, body: PlanoCreate, db: DbDep, user: UserDep):
    mid = _municipio_id(user)
    r = await db.execute(
        select(PropostaInvestSUS).where(
            and_(PropostaInvestSUS.id == proposta_id, PropostaInvestSUS.municipio_id == mid)
        )
    )
    if not r.scalar_one_or_none():
        raise HTTPException(404)
    dados = body.model_dump()
    for campo_data in ("data_elaboracao", "data_envio", "data_aprovacao"):
        if dados.get(campo_data):
            try:
                dados[campo_data] = date.fromisoformat(dados[campo_data])
            except Exception:
                dados[campo_data] = None
    pt = PlanoTrabalho(proposta_id=proposta_id, **dados)
    db.add(pt)
    await db.commit()
    await db.refresh(pt)
    return {"id": pt.id}


@router.post("/planos/{plano_id}/acoes", status_code=201)
async def adicionar_acao(plano_id: int, body: AcaoCreate, db: DbDep, user: UserDep):
    r = await db.execute(
        select(PlanoTrabalho)
        .join(PropostaInvestSUS, PlanoTrabalho.proposta_id == PropostaInvestSUS.id)
        .where(and_(PlanoTrabalho.id == plano_id, PropostaInvestSUS.municipio_id == _municipio_id(user)))
    )
    if not r.scalar_one_or_none():
        raise HTTPException(404)
    ac = AcaoServico(plano_id=plano_id, **body.model_dump())
    db.add(ac)
    await db.commit()
    return {"id": ac.id}


# ── Relatório de acompanhamento ───────────────────────────────────────────────

@router.get("/relatorio")
async def relatorio_acompanhamento(
    db: DbDep,
    user: UserDep,
    exercicio: int = Query(None),
    situacao: str = Query(None),
    modalidade: str = Query(None),
    fase: str = Query(None),
    tipo_recurso: str = Query(None),
):
    """Dados do relatório de acompanhamento (escopo federal), já nas colunas do modelo
    "RELATÓRIO — INVESTSUS": Nº Proposta, Parlamentar/Autoria, Partido/UF, Objeto/Programa,
    Situação (+ oficial), Valor Global, Repassado e Ano, agrupados por modalidade."""
    return await _dados_relatorio(db, _municipio_id(user), exercicio, situacao, modalidade, fase,
                                  _tipo_recurso(tipo_recurso))


@router.get("/relatorio/exportar")
async def exportar_relatorio_acompanhamento(
    db: DbDep,
    user: UserDep,
    formato: str = Query("pdf"),
    exercicio: int = Query(None),
    situacao: str = Query(None),
    modalidade: str = Query(None),
    fase: str = Query(None),
    tipo_recurso: str = Query(None),
):
    """PDF/Excel do relatório de acompanhamento no modelo institucional do ERSUS 360.
    Sempre do município da sessão (nunca vindo do cliente)."""
    from fastapi.responses import Response
    from services import relatorio_modelo_investsus as modelo

    if formato not in ("pdf", "xlsx"):
        raise HTTPException(422, "Formato deve ser pdf ou xlsx.")
    mid = _municipio_id(user)
    tipo_recurso = _tipo_recurso(tipo_recurso)
    dados = await _dados_relatorio(db, mid, exercicio, situacao, modalidade, fase, tipo_recurso)
    filtros = []
    if tipo_recurso:
        filtros.append(f"Tipo de recurso: {modelo.TIPOS_RECURSO[tipo_recurso]}")
    if exercicio:
        filtros.append(f"Exercício {exercicio}")
    if situacao:
        filtros.append(f"Situação: {modelo.rotulo_situacao(situacao)}")
    if modalidade:
        filtros.append(fed.MODALIDADES.get(modalidade, {}).get("rotulo", modalidade))
    if fase:
        filtros.append(f"Fase: {fed.FASES.get(fase, fase)}")
    mun = user.municipio or ""
    uf = getattr(user, "municipio_uf", None)
    doc = modelo.Documento(
        titulo="InvestSUS",
        subtitulo=f"Emendas, Propostas e Execução · FMS {mun}{('/' + uf) if uf else ''}",
        periodo=modelo.periodo_padrao(None),
        filtros=" · ".join(filtros),
        grupos=modelo.montar_grupos([(ln["modalidade_chave"], _linha_modelo(ln)) for ln in dados["linhas"]]),
    )
    ident = modelo.Identificacao(
        municipio=mun, uf=uf, ibge=user.municipio_ibge, cnpj_fundo=getattr(user, "municipio_cnpj_fundo", None),
        responsavel=user.nome or user.username,
        perfil="administrador_geral" if getattr(user, "administrador_geral", False) else (user.role or ""))
    conteudo = modelo.pdf(doc, ident) if formato == "pdf" else modelo.xlsx(doc, ident)
    mime = ("application/pdf" if formato == "pdf"
            else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    nome = f"investsus_acompanhamento_{exercicio or 'todos'}_{date.today():%Y%m%d}.{formato}"
    return Response(conteudo, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{nome}"'})


def _linha_modelo(ln: dict):
    from services.relatorio_modelo_investsus import LinhaProposta
    return LinhaProposta(numero=ln["numero_proposta"], autoria=ln["autoria"], partido_uf=ln["partido_uf"],
                         objeto=ln["objeto_programa"], situacao=ln["situacao_rotulo"],
                         situacao_oficial=ln["situacao_original"] or None, valor_global=ln["valor_global"],
                         repassado=ln["valor_repassado"], ano=ln["exercicio"], tipo=ln["tipo"],
                         tipo_oficial=ln["tipo_oficial"], tipo_origem=ln["tipo_origem"])


async def _dados_relatorio(db, mid: int, exercicio, situacao, modalidade, fase, tipo_recurso=None) -> dict:
    from services import investsus_execucao as ex
    from services import relatorio_modelo_investsus as modelo

    stmt = (
        select(PropostaInvestSUS)
        .options(
            selectinload(PropostaInvestSUS.parlamentar),
            selectinload(PropostaInvestSUS.programa),
            selectinload(PropostaInvestSUS.naturezas_despesa),
            selectinload(PropostaInvestSUS.pareceres),
            selectinload(PropostaInvestSUS.pagamentos_investsus),
            selectinload(PropostaInvestSUS.alertas_investsus),
        )
        .where(PropostaInvestSUS.municipio_id == mid, _filtro_escopo(), _filtro_visivel())
    )
    if exercicio:
        stmt = stmt.where(PropostaInvestSUS.exercicio == exercicio)
    if situacao:
        stmt = stmt.where(PropostaInvestSUS.situacao_normalizada == situacao)
    stmt = _filtrar_modalidade_fase(stmt, modalidade, fase)

    result = await db.execute(stmt)
    props = _do_tipo(result.scalars().all(), tipo_recurso)

    sd = modelo.SEM_DADO
    linhas = []
    for p in props:
        mod = _modalidade_de(p)
        sit = p.situacao_normalizada.value if p.situacao_normalizada else None
        parl = p.parlamentar
        # Repassado: parcelas FNS registradas; sem parcelas, o valor pago informado pelo InvestSUS
        repassado = ex.recebido_fns(p, p.pagamentos_investsus or [])["valor"]
        vglobal = modelo.valor_global(fed.valor_aprovado_efetivo(p), p.valor_proposta, p.valor_indicado)
        programa = (p.programa.nome if p.programa else None) or p.acao_orcamentaria or p.componente
        tipo_of = modelo.tipo_oficial_de(p.payload_original)
        tipo, tipo_origem = modelo.classificar_tipo(mod, p.componente, tipo_of, modelo.programas_oficiais_de(p))
        linhas.append({
            "tipo": tipo,
            "tipo_origem": tipo_origem,
            "tipo_oficial": tipo_of,
            "id": p.id,
            "numero_proposta": p.numero_proposta,
            "numero_emenda": p.numero_emenda,
            "exercicio": p.exercicio,
            "esfera": p.esfera or fed.ESFERA_FEDERAL,
            "modalidade_chave": mod,
            "modalidade": fed.MODALIDADES.get(mod, {}).get("rotulo", "A classificar"),
            "fase": fed.FASES.get(fed.fase_de(sit) or "", ""),
            "parlamentar": parl.nome if parl else "",
            "partido_uf": modelo.partido_uf(mod, parl.partido if parl else None, parl.uf if parl else None,
                                            bool(parl)),
            "autoria": modelo.autoria(mod, parl.nome if parl else None),
            "programa": programa or sd,
            "objeto_programa": p.objeto or p.finalidade or programa or sd,
            "componente": p.componente or "",
            "tipo_financiamento": p.tipo_financiamento or "",
            "entidade": p.entidade_nome or p.fundo_saude or sd,
            "cnpj": p.entidade_cnpj or "",
            "objeto": (p.objeto or "")[:200],
            "situacao_original": p.situacao_original or "",
            "situacao_normalizada": sit or "",
            "situacao_rotulo": modelo.rotulo_situacao(sit),
            "valor_global": vglobal,
            "valor_repassado": repassado,
            "perc_repassado": round(repassado / vglobal * 100, 1) if vglobal else None,
            "valor_indicado": p.valor_indicado,
            "valor_aprovado": fed.valor_aprovado_efetivo(p),
            "valor_empenhado": p.valor_empenhado,
            "valor_pago": p.valor_pago,
            "valor_executado": p.valor_executado,
            "saldo_bancario": p.saldo_bancario,
            "perc_fisico": p.perc_fisico,
            "perc_financeiro": p.perc_financeiro,
            "portaria_numero": p.portaria_numero or "",
            "empenho_numero": p.empenho_numero or "",
            "prazo_vigencia": str(p.prazo_vigencia) if p.prazo_vigencia else "",
            "ultima_consulta": str(p.ultima_consulta_investsus) if p.ultima_consulta_investsus else "",
            "total_pareceres": len(p.pareceres),
            "alertas_abertos": sum(1 for a in p.alertas_investsus if not a.resolvido),
            "responsavel_interno": p.responsavel_interno or "",
            "prioridade": p.prioridade or "",
            "observacoes_internas": p.observacoes_internas or "",
        })
    linhas.sort(key=lambda ln: (-(ln["valor_global"] or 0), ln["numero_proposta"] or ""))

    grupos = []
    for g in modelo.montar_grupos([(ln["modalidade_chave"], _linha_modelo(ln)) for ln in linhas]):
        grupos.append({"modalidade": g.chave, "rotulo": g.cfg["rotulo"], "curto": g.cfg["curto"],
                       "qtd": len(g.linhas), "valor_global": g.total_global, "valor_repassado": g.total_repassado})

    totais = {
        "total_propostas": len(props),
        "total_global": round(sum(ln["valor_global"] or 0 for ln in linhas), 2),
        "total_repassado": round(sum(ln["valor_repassado"] for ln in linhas), 2),
        "total_indicado": sum(p.valor_indicado or 0 for p in props),
        "total_aprovado": sum(fed.valor_aprovado_efetivo(p) for p in props),
        "total_empenhado": sum(p.valor_empenhado or 0 for p in props),
        "total_pago": sum(p.valor_pago or 0 for p in props),
        "total_executado": sum(p.valor_executado or 0 for p in props),
    }

    return {"linhas": linhas, "grupos": grupos, "totais": totais, "municipio_id": mid, "exercicio": exercicio}


def _parse_float(v: Any) -> float:
    if v is None:
        return 0.0
    try:
        return float(str(v).replace("R$", "").replace(".", "").replace(",", ".").strip())
    except Exception:
        return 0.0


def _parse_int(v: Any) -> int | None:
    if v is None:
        return None
    try:
        return int(str(v).strip())
    except Exception:
        return None


# ── Seed InvestSUS (dados do exemplo real de Apuí) ───────────────────────────

@router.post("/seed-exemplo-apui", include_in_schema=False)
async def seed_exemplo_apui(db: DbDep, user: UserDep):
    """
    Insere o exemplo real de Apuí para validação.
    Endpoint restrito — apenas superadmin.
    """
    if not user.administrador_geral and user.role != "admin":
        raise HTTPException(403, "Acesso restrito")
    if user.municipio_ibge != "1300144":
        # o exemplo contém dados reais de Apuí: nunca gravar em outro município
        raise HTTPException(403, "Exemplo disponível somente para Apuí/AM")

    mid = _municipio_id(user)

    # Verificar se já existe
    r = await db.execute(
        select(PropostaInvestSUS.id).where(
            and_(
                PropostaInvestSUS.municipio_id == mid,
                PropostaInvestSUS.numero_proposta == "36000820396202600",
            )
        )
    )
    if r.scalar_one_or_none():
        return {"ok": True, "mensagem": "Exemplo já cadastrado"}

    # Programa
    prog_stmt = await db.execute(
        select(ProgramaInvestSUS).where(ProgramaInvestSUS.nome.ilike("%Incremento ao Custeio%Especializada%"))
    )
    prog = prog_stmt.scalar_one_or_none()
    if not prog:
        prog = ProgramaInvestSUS(
            nome="Incremento ao Custeio de Serviços da Atenção Especializada à Saúde",
            bloco="MAC",
            tipo_financiamento="custeio",
        )
        db.add(prog)
        await db.flush()

    # Proposta
    prop = PropostaInvestSUS(
        municipio_id=mid,
        numero_proposta="36000820396202600",
        exercicio=2026,
        programa_id=prog.id,
        tipo_emenda=TipoEmenda.INDIVIDUAL,
        modalidade="rp6",
        esfera=fed.ESFERA_FEDERAL,
        entidade_nome="Secretaria Municipal de Saúde de Apuí",
        entidade_municipio="Apuí",
        entidade_uf="AM",
        fundo_saude="Fundo Municipal de Saúde de Apuí",
        entidade_cnpj="12.834.320/0001-26",
        valor_indicado=100000.0,
        valor_proposta=100000.0,
        valor_aprovado=100000.0,
        valor_empenhado=100000.0,
        valor_pago=0.0,
        objeto="Incremento ao custeio de serviços da atenção especializada à saúde",
        componente="MAC",
        tipo_financiamento="custeio",
        situacao_original="Proposta Empenhada aguardando Formalização",
        situacao_normalizada=SituacaoNormalizada.EMPENHADA_AGUARDANDO_FORMALIZACAO,
        responsavel_interno="Euler Ramos",
        fonte_dado="manual",
        criado_por=user.nome,
        atualizado_por=user.nome,
    )
    db.add(prop)
    await db.flush()

    # Unidade beneficiada
    unidade = UnidadeBeneficiada(
        proposta_id=prop.id,
        cnes="6820662",
        nome_estabelecimento="Secretaria Municipal de Saúde de Apuí",
        municipio="Apuí",
        esfera_gestao="Municipal",
        valor_destinado=100000.0,
        objeto_destinado="Incremento ao custeio especializado",
    )
    db.add(unidade)
    await db.flush()

    # Natureza de despesa
    nd = NaturezaDespesa(
        proposta_id=prop.id,
        codigo="339030",
        descricao="Material de Consumo",
        categoria_economica="Despesas Correntes",
        grupo="Outras Despesas Correntes",
        valor_previsto=100000.0,
    )
    db.add(nd)

    # Pareceres (exemplo real: diligência 30/07 + favorável 31/07)
    p1 = Parecer(
        proposta_id=prop.id,
        area_responsavel="CGOF/DRAC - Coordenação-Geral de Gestão Orçamentária e Financeira",
        sigla_area="CGOF/DRAC",
        data_parecer=date(2026, 7, 30),
        tipo=TipoParecer.MERITO,
        resultado=ResultadoParecer.DILIGENCIA,
        texto="Apresentar justificativa",
        eh_diligencia=True,
    )
    db.add(p1)

    p2 = Parecer(
        proposta_id=prop.id,
        area_responsavel="CGOF/DRAC - Coordenação-Geral de Gestão Orçamentária e Financeira",
        sigla_area="CGOF/DRAC",
        data_parecer=date(2026, 7, 31),
        tipo=TipoParecer.MERITO,
        resultado=ResultadoParecer.FAVORAVEL,
        texto="Parecer de Mérito — Favorável",
        eh_diligencia=False,
    )
    db.add(p2)

    # Histórico
    db.add(HistoricoSituacao(
        proposta_id=prop.id, situacao_nova="Proposta cadastrada",
        situacao_norm_nova=SituacaoNormalizada.PROPOSTA_CADASTRADA.value,
        usuario=user.nome, origem="manual",
    ))
    db.add(HistoricoSituacao(
        proposta_id=prop.id, situacao_anterior="Proposta cadastrada",
        situacao_nova="Em diligência", situacao_norm_nova=SituacaoNormalizada.EM_DILIGENCIA.value,
        data_evento=datetime(2026, 7, 30), usuario=user.nome, origem="manual",
    ))
    db.add(HistoricoSituacao(
        proposta_id=prop.id, situacao_anterior="Em diligência",
        situacao_nova="Proposta Empenhada aguardando Formalização",
        situacao_norm_nova=SituacaoNormalizada.EMPENHADA_AGUARDANDO_FORMALIZACAO.value,
        data_evento=datetime(2026, 7, 31), usuario=user.nome, origem="manual",
    ))

    # Alerta automático para formalização
    db.add(AlertaInvestSUS(
        proposta_id=prop.id, municipio_id=mid,
        tipo_alerta="formalização_pendente",
        nivel=NivelAlertaInvest.URGENTE,
        titulo="Proposta empenhada aguarda formalização",
        descricao="Proposta 36000820396202600 foi empenhada mas ainda não foi formalizada.",
        providencia="Acompanhar publicação da portaria e assinatura do instrumento de formalização.",
        responsavel="Euler Ramos",
    ))

    await db.commit()
    return {"ok": True, "proposta_id": prop.id, "numero": "36000820396202600"}


# ── Sincronização federal com o InvestSUS ─────────────────────────────────────
# Escopo: services/investsus_federal.py — só itens de esfera habilitada (federal).
# Regras da movimentação:
#   • o status OFICIAL (situacao_original) é preservado como veio da fonte;
#   • qualquer mudança no texto oficial OU na situação normalizada gera uma linha no
#     histórico e, conforme a nova fase, um alerta (diligência = urgente, rejeição = crítico);
#   • campos internos dos técnicos (responsável, observações, prioridade, DigiSUS…) nunca
#     são sobrescritos pela sincronização.
import asyncio as _asyncio
import uuid as _uuid
_sync_jobs: dict = {}   # job_id → {status, resultado, erro, municipio_id}

# CNPJ do Fundo de Apuí/AM — era fixo no código; mantido só como fallback do município
# legado enquanto Municipio.cnpj_fundo não estiver preenchido no cadastro.
_CNPJ_FUNDO_LEGADO_APUI = "12834320000126"

_ROTULO_NIVEL_GERAL = {"critico": "critico", "urgente": "critico", "atencao": "atencao", "informativo": "info"}


def _pode_sincronizar(user: UserOut) -> None:
    if not user.administrador_geral and user.role not in ("admin", "gestor", "financeiro"):
        raise HTTPException(403, "Acesso restrito")


async def _dados_fundo(db, mid: int) -> dict:
    """CNPJ do Fundo, nome e UF do município — o CNPJ consultado é sempre o do município da sessão."""
    from models.municipio import Municipio
    m = (await db.execute(select(Municipio).where(Municipio.id == mid))).scalar_one_or_none()
    if not m:
        raise HTTPException(404, "Município não encontrado")
    from services.investsus_scraper import somente_digitos
    cnpj = somente_digitos(m.cnpj_fundo)
    if len(cnpj) != 14 and m.codigo_ibge == IBGE_LEGADO:
        cnpj = _CNPJ_FUNDO_LEGADO_APUI
    return {"cnpj": cnpj, "nome": m.nome, "uf": m.uf, "ibge": m.codigo_ibge}


def _formatar_cnpj(d: str) -> str:
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}" if len(d) == 14 else d


def _credenciais_investsus(ctx: MunicipioContexto | None = None) -> dict[str, str]:
    from tenancy.credenciais import SISTEMAS, credencial
    ctx = ctx or municipio_atual()
    return {campo: credencial("INVESTSUS", campo, ctx) for campo in SISTEMAS["INVESTSUS"]["campos"]}


async def _registrar_alertas(db, prop: PropostaInvestSUS, mid: int, alertas: list[dict]) -> int:
    """Grava alertas da proposta sem duplicar um alerta aberto do mesmo tipo; os urgentes e
    críticos também vão para a central de Alertas do ERSUS360 (sino / página Alertas)."""
    from models.alerta import Alerta, SeveridadeAlerta
    gravados = 0
    for a in alertas:
        ja = (await db.execute(select(AlertaInvestSUS.id).where(
            AlertaInvestSUS.proposta_id == prop.id,
            AlertaInvestSUS.tipo_alerta == a["tipo_alerta"],
            AlertaInvestSUS.resolvido == False,  # noqa: E712
        ))).first()
        if ja:
            continue
        db.add(AlertaInvestSUS(
            proposta_id=prop.id, municipio_id=mid, tipo_alerta=a["tipo_alerta"],
            nivel=NivelAlertaInvest(a["nivel"]), titulo=a["titulo"][:300],
            descricao=a.get("descricao"), providencia=a.get("providencia"),
            prazo=a.get("prazo"), responsavel=prop.responsavel_interno,
        ))
        if a["nivel"] in ("urgente", "critico"):
            db.add(Alerta(
                municipio_id=mid, titulo=a["titulo"][:200], descricao=a.get("descricao") or "",
                modulo="InvestSUS", severidade=SeveridadeAlerta(_ROTULO_NIVEL_GERAL[a["nivel"]]),
            ))
        gravados += 1
    return gravados


def _modalidade_valida(valor: str | None) -> str | None:
    if valor is None:
        return None
    if valor not in fed.MODALIDADES_VALIDAS:
        raise HTTPException(422, f"Modalidade inválida: {valor}. Use rp6, rp7, rp8 ou programa.")
    return valor


async def aplicar_propostas_federais(dados: dict, mid: int, db, origem: str) -> dict:
    """Upsert das propostas normalizadas (formato de services/investsus_scraper) com
    detecção de mudança de situação, histórico e alertas. Compartilhado pela sincronização
    do servidor, pelo relay do bookmarklet, pela leitura da tela e pelo job diário."""
    cont = {"criadas": 0, "atualizadas": 0, "movimentacoes": 0, "alertas": 0,
            "fora_escopo": int(dados.get("fora_escopo") or 0)}
    ts = dados.get("sincronizado_em") or datetime.utcnow().isoformat() + "Z"
    hoje = date.today()
    vistos: set[str] = set()

    agora = datetime.utcnow()
    for item in dados.get("propostas", []):
        numero = str(item.get("numero_proposta") or "").strip()
        if not numero or numero == "-" or numero in vistos:
            continue
        vistos.add(numero)
        if not fed.esfera_habilitada(item.get("esfera")):
            cont["fora_escopo"] += 1  # escopo federal: item estadual não é captado
            continue

        sit_txt = str(item.get("situacao_raw") or "").strip()
        sit_val = fed.classificar_situacao(sit_txt)
        sit_norm = SituacaoNormalizada(sit_val) if sit_val else None
        valor_global = float(item.get("valor_global") or 0)
        valor_pago = float(item.get("valor_repassado") or 0)
        if not valor_pago and sit_val == "totalmente_paga":
            valor_pago = valor_global  # a lista do InvestSUS só traz "valor"; paga = valor integral
        modalidade = item.get("modalidade")
        if modalidade not in fed.MODALIDADES_VALIDAS:
            modalidade = fed.MODALIDADE_A_CLASSIFICAR

        prop = (await db.execute(select(PropostaInvestSUS).where(
            PropostaInvestSUS.municipio_id == mid, PropostaInvestSUS.numero_proposta == numero,
        ))).scalar_one_or_none()

        if prop:
            txt_ant = prop.situacao_original
            norm_ant = prop.situacao_normalizada.value if prop.situacao_normalizada else None
            # campos oficiais (vindos da fonte)
            if valor_global:
                prop.valor_indicado = valor_global
                prop.valor_proposta = valor_global
            if item.get("valor_aprovado"):
                prop.valor_aprovado = float(item["valor_aprovado"])
            elif fed.fase_de(sit_val) in fed.FASES_SEM_APROVACAO and \
                    prop.fonte_dado in fed._FONTES_VALOR_DERIVADO:
                prop.valor_aprovado = 0.0  # antes era cópia do valor indicado
            # Com os repasses oficiais já importados (detalhe da proposta), o valor pago é a
            # soma deles — a lista não deve sobrescrevê-lo com o valor integral estimado.
            if valor_pago and not (await db.execute(select(func.count(PagamentoInvestSUS.id)).where(
                    PagamentoInvestSUS.proposta_id == prop.id,
                    PagamentoInvestSUS.fonte_oficial == _FONTE_REPASSE))).scalar():
                prop.valor_pago = valor_pago
            if item.get("valor_executado"):
                prop.valor_executado = float(item["valor_executado"])
            for campo in ("objeto", "numero_instrumento", "numero_emenda"):
                if item.get(campo):
                    setattr(prop, campo, item[campo])
            # Classificação oficial (tipo da proposta no InvestSUS) só preenche o que está vazio:
            # a classificação feita pelo técnico não é sobrescrita.
            for campo in ("componente", "tipo_financiamento"):
                if item.get(campo) and not getattr(prop, campo):
                    setattr(prop, campo, item[campo])
            if item.get("raw") is not None:
                prop.payload_original = item["raw"]
            prop.esfera = item.get("esfera") or fed.ESFERA_FEDERAL
            # modalidade: o dado oficial prevalece; sem informação na fonte, mantém a
            # classificação feita pelo técnico
            if modalidade != fed.MODALIDADE_A_CLASSIFICAR or not prop.modalidade:
                prop.modalidade = modalidade
                prop.tipo_emenda = TipoEmenda(fed.tipo_emenda_de_modalidade(modalidade))
            if sit_txt:
                prop.situacao_original = sit_txt
            if sit_norm:
                prop.situacao_normalizada = sit_norm
            if item.get("exercicio") and item.get("fonte") == "investsus":
                prop.exercicio = int(item["exercicio"])
            prop.ultima_consulta_investsus = hoje
            prop.atualizado_por = f"sincronizacao:{origem}"

            norm_nova = prop.situacao_normalizada.value if prop.situacao_normalizada else None
            texto_mudou = bool(sit_txt) and fed._norm(sit_txt) != fed._norm(txt_ant)
            if texto_mudou or norm_nova != norm_ant:
                db.add(HistoricoSituacao(
                    proposta_id=prop.id,
                    situacao_anterior=txt_ant or norm_ant,
                    situacao_nova=sit_txt or norm_nova or "",
                    situacao_norm_anterior=norm_ant,
                    situacao_norm_nova=norm_nova,
                    usuario="sincronizacao",
                    origem=origem,
                    observacao=f"Mudança detectada na sincronização ({origem}) em {ts}",
                ))
                cont["movimentacoes"] += 1
                cont["alertas"] += await _registrar_alertas(db, prop, mid, fed.alertas_de_movimento(
                    nova=False, fase_anterior=fed.fase_de(norm_ant), fase_nova=fed.fase_de(norm_nova),
                    situacao_anterior=txt_ant, situacao_nova=sit_txt or norm_nova, numero=numero,
                ))
            cont["atualizadas"] += 1
        elif fed.fase_de(sit_val) == "cancelada":
            # proposta cancelada que não existe no ERSUS360 não é criada (o InvestSUS não a lista)
            cont["canceladas_ignoradas"] = cont.get("canceladas_ignoradas", 0) + 1
            continue
        else:
            situacao = sit_norm or SituacaoNormalizada.EM_ANALISE
            prop = PropostaInvestSUS(
                municipio_id=mid,
                numero_proposta=numero,
                numero_emenda=item.get("numero_emenda"),
                numero_instrumento=item.get("numero_instrumento") or "",
                objeto=item.get("objeto") or "",
                esfera=item.get("esfera") or fed.ESFERA_FEDERAL,
                modalidade=modalidade,
                tipo_emenda=TipoEmenda(fed.tipo_emenda_de_modalidade(modalidade)),
                componente=item.get("componente"),
                tipo_financiamento=item.get("tipo_financiamento"),
                valor_indicado=valor_global,
                valor_proposta=valor_global,
                valor_aprovado=float(item.get("valor_aprovado") or 0),
                valor_pago=valor_pago,
                valor_executado=float(item.get("valor_executado") or 0),
                situacao_original=sit_txt,
                situacao_normalizada=situacao,
                exercicio=item.get("exercicio") or hoje.year,
                entidade_cnpj=_formatar_cnpj(item.get("cnpj_proponente") or ""),
                fonte_dado=item.get("fonte") or origem,
                payload_original=item.get("raw"),
                ultima_consulta_investsus=hoje,
                criado_por=f"sincronizacao:{origem}",
                atualizado_por=f"sincronizacao:{origem}",
            )
            db.add(prop)
            await db.flush()
            db.add(HistoricoSituacao(
                proposta_id=prop.id,
                situacao_nova=sit_txt or situacao.value,
                situacao_norm_nova=situacao.value,
                usuario="sincronizacao",
                origem=origem,
                observacao=f"Proposta captada na sincronização ({origem}) em {ts}",
            ))
            cont["alertas"] += await _registrar_alertas(db, prop, mid, fed.alertas_de_movimento(
                nova=True, fase_anterior=None, fase_nova=fed.fase_de(situacao.value),
                situacao_anterior=None, situacao_nova=sit_txt or situacao.value, numero=numero,
            ))
            cont["criadas"] += 1
        if item.get("fonte") == "investsus":
            prop.conferencia_investsus, prop.conferida_em = "conferida", agora

    await db.commit()
    return cont


async def conferir_com_investsus(db, mid: int, numeros_investsus: set[str], anos: list[int]) -> dict:
    """Depois de uma captura COMPLETA da lista do InvestSUS (todos os exercícios, sem erro):
    proposta federal do município que não veio na lista sai dos totais — "fora_periodo" se o
    exercício não é acompanhado; "nao_encontrada" se é (ex.: emenda importada do Portal da
    Transparência, cujo número é o da emenda e não o da proposta, cadastro manual/CSV ou
    proposta excluída no MS). Nada é apagado."""
    props = (await db.execute(select(PropostaInvestSUS).where(
        PropostaInvestSUS.municipio_id == mid, _filtro_escopo()))).scalars().all()
    agora = datetime.utcnow()
    ausentes, fora = [], []
    for p in props:
        if p.numero_proposta in numeros_investsus:
            p.conferencia_investsus, p.conferida_em = "conferida", agora
        elif anos and p.exercicio is not None and p.exercicio not in anos:
            p.conferencia_investsus, p.conferida_em = "fora_periodo", agora
            fora.append(p)
        else:
            p.conferencia_investsus, p.conferida_em = "nao_encontrada", agora
            ausentes.append(p)
    await db.commit()
    return {
        "anos": anos,
        "conferidas": len(props) - len(ausentes) - len(fora),
        "nao_encontradas": len(ausentes),
        "nao_encontradas_valor": round(sum(p.valor_indicado or 0 for p in ausentes), 2),
        "fora_periodo": len(fora),
        "fora_periodo_valor": round(sum(p.valor_indicado or 0 for p in fora), 2),
        "conferido_em": agora.isoformat(),
    }


async def executar_sincronizacao(mid: int, fonte: str, cred: dict[str, str]) -> dict:
    """Busca na fonte federal e aplica no município `mid`. Usado pelo job de background
    (botão Sincronizar) e pelo job diário do scheduler."""
    from services.investsus_scraper import sincronizar_investsus, sincronizar_transparencia
    from database import AsyncSessionLocal

    if not fed.fonte_permitida(fonte):
        raise ValueError(f"Fonte fora do escopo habilitado: {fonte}")
    async with AsyncSessionLocal() as db:
        fundo = await _dados_fundo(db, mid)
    if fonte == "transparencia":
        dados = await sincronizar_transparencia(fundo["cnpj"], fundo["nome"], fundo["uf"])
    else:
        dados = await sincronizar_investsus(fundo["cnpj"], fundo["ibge"], cred)

    if not dados.get("propostas") and dados.get("erros"):
        raise RuntimeError("; ".join(e.get("erro", str(e)) for e in dados["erros"]))

    async with AsyncSessionLocal() as db:
        cont = await aplicar_propostas_federais(dados, mid, db, origem=f"sincronizacao_{fonte}")
        if fonte == "investsus" and not dados.get("erros"):
            from services.investsus_scraper import exercicios_investsus
            cont["conferencia"] = await registrar_conferencia(db, mid, dados, exercicios_investsus(),
                                                              "sincronizacao")
    return {
        "ok": True,
        "fonte": fonte,
        "sincronizado_em": dados["sincronizado_em"],
        "propostas_encontradas": len(dados["propostas"]),
        **cont,
        "descartadas_outra_localidade": dados.get("descartadas_outra_localidade", 0),
        "erros": dados.get("erros", []),
    }


async def _executar_sync_job(job_id: str, mid: int, fonte: str, cred: dict[str, str]) -> None:
    """Roda a sincronização em background e guarda o resultado em _sync_jobs."""
    _sync_jobs[job_id]["status"] = "rodando"
    try:
        resultado = await _asyncio.wait_for(executar_sincronizacao(mid, fonte, cred), timeout=90)
        _sync_jobs[job_id].update({"status": "concluido", "resultado": resultado})
    except _asyncio.TimeoutError:
        _sync_jobs[job_id].update({
            "status": "erro",
            "erro": "Tempo limite excedido (90s) — a fonte externa ou a gravação no banco demorou demais. Tente novamente.",
        })
    except Exception as exc:
        _sync_jobs[job_id].update({"status": "erro", "erro": str(exc)})


@router.post("/sincronizar")
async def sincronizar_com_investsus(user: UserDep, fonte: str = Query("investsus")):
    """
    Inicia a sincronização das propostas FEDERAIS do Fundo do município da sessão e
    retorna job_id; consulte GET /api/investsus/sincronizar/{job_id}.

    fonte="investsus" (padrão): portal InvestSUS com o acesso gov.br do município
      (INVESTSUS_COOKIE/TOKEN/CPF+SENHA com sufixo _{IBGE7}).
    fonte="transparencia": emendas federais via Portal da Transparência CGU.
    """
    _pode_sincronizar(user)
    import os
    if not fed.fonte_permitida(fonte):
        raise HTTPException(400, f"Fonte '{fonte}' fora do escopo habilitado (somente fontes federais).")
    ctx = municipio_atual()
    cred: dict[str, str] = {}
    if fonte == "transparencia":
        if not os.getenv("TRANSPARENCIA_API_KEY", "").strip():
            raise HTTPException(400, detail={
                "erro": "TRANSPARENCIA_API_KEY não configurada",
                "instrucao": "Obtenha uma chave gratuita em portaldatransparencia.gov.br/api-de-dados "
                             "e configure TRANSPARENCIA_API_KEY nas variáveis do servidor.",
            })
    else:
        from tenancy.credenciais import configurado
        if not configurado("INVESTSUS", ctx):
            raise HTTPException(400, detail={
                "erro": "Credenciais do InvestSUS não configuradas para este município",
                "instrucao": (
                    f"Configure INVESTSUS_COOKIE_{ctx.ibge} (sessão do portal após login gov.br) ou "
                    f"INVESTSUS_CPF_{ctx.ibge} + INVESTSUS_SENHA_{ctx.ibge} nas variáveis do servidor — "
                    "ou use fonte=\"transparencia\"."
                ),
            })
        cred = _credenciais_investsus(ctx)

    mid = _municipio_id(user)
    job_id = str(_uuid.uuid4())
    _sync_jobs[job_id] = {"status": "iniciado", "resultado": None, "erro": None, "municipio_id": mid}
    _asyncio.create_task(_executar_sync_job(job_id, mid, fonte, cred))
    return {"job_id": job_id, "status": "iniciado"}


async def verificar_prazos_diligencia(db, mid: int, hoje: date | None = None) -> int:
    """Alertas de prazo de resposta a diligências sem resposta registrada: 7 dias (atenção),
    3 dias (urgente), vencido (crítico). Um único alerta aberto por proposta, que escala de
    nível conforme o prazo se aproxima. Retorna quantos alertas foram criados/escalados."""
    hoje = hoje or date.today()
    pendentes = (await db.execute(
        select(Parecer, PropostaInvestSUS)
        .join(PropostaInvestSUS, Parecer.proposta_id == PropostaInvestSUS.id)
        .where(
            PropostaInvestSUS.municipio_id == mid, _filtro_escopo(), _filtro_visivel(),
            Parecer.eh_diligencia == True,  # noqa: E712
            Parecer.prazo_resposta.is_not(None), Parecer.data_resposta.is_(None),
        )
    )).all()
    ordem = ["informativo", "atencao", "urgente", "critico"]
    alterados = 0
    for parecer, prop in pendentes:
        dias = (parecer.prazo_resposta - hoje).days
        nivel = fed.nivel_prazo_diligencia(dias)
        if not nivel:
            continue
        quando = "venceu" if dias < 0 else ("vence hoje" if dias == 0 else f"vence em {dias} dia(s)")
        titulo = f"Prazo de diligência {quando} — {prop.numero_proposta}"
        descricao = (f"Diligência de {parecer.sigla_area or parecer.area_responsavel or 'área técnica do MS'}"
                     f" com prazo de resposta em {parecer.prazo_resposta.strftime('%d/%m/%Y')}.")
        aberto = (await db.execute(select(AlertaInvestSUS).where(
            AlertaInvestSUS.proposta_id == prop.id, AlertaInvestSUS.tipo_alerta == "prazo_diligencia",
            AlertaInvestSUS.resolvido == False,  # noqa: E712
        ))).scalar_one_or_none()
        if aberto:
            if ordem.index(nivel) > ordem.index(aberto.nivel.value):
                aberto.nivel, aberto.titulo, aberto.descricao = NivelAlertaInvest(nivel), titulo, descricao
                if nivel in ("urgente", "critico"):
                    from models.alerta import Alerta, SeveridadeAlerta
                    db.add(Alerta(municipio_id=mid, titulo=titulo[:200], descricao=descricao, modulo="InvestSUS",
                                  severidade=SeveridadeAlerta(_ROTULO_NIVEL_GERAL[nivel])))
                alterados += 1
            continue
        alterados += await _registrar_alertas(db, prop, mid, [{
            "tipo_alerta": "prazo_diligencia", "nivel": nivel, "titulo": titulo, "descricao": descricao,
            "providencia": "Responder à diligência no InvestSUS e registrar a resposta no ERSUS360.",
            "prazo": parecer.prazo_resposta,
        }])
    await db.commit()
    return alterados


@router.get("/sincronizar/{job_id}")
async def status_sync_job(job_id: str, user: UserDep):
    """Retorna status do job de sincronização."""
    _pode_sincronizar(user)
    job = _sync_jobs.get(job_id)
    if not job or job.get("municipio_id") != _municipio_id(user):
        raise HTTPException(404, "Job não encontrado")
    return job


@router.post("/sincronizar-dados")
async def salvar_dados_sincronizados(payload: dict, db: DbDep, user: UserDep):
    """
    Recebe linhas lidas pelo navegador na TELA de Propostas do InvestSUS
    (numero_proposta, tipo_recurso_raw, tipo_raw, situacao_raw, valor_global) — usado
    quando o servidor não alcança .gov.br. payload: { propostas: [...], sincronizado_em }
    """
    _pode_sincronizar(user)
    from services.investsus_scraper import normalizar_item_tela
    mid = _municipio_id(user)
    fundo = await _dados_fundo(db, mid)
    dados = {
        "propostas": [normalizar_item_tela(it, fundo["cnpj"]) for it in payload.get("propostas", [])],
        "sincronizado_em": payload.get("sincronizado_em") or datetime.utcnow().isoformat() + "Z",
    }
    cont = await aplicar_propostas_federais(dados, mid, db, origem="sincronizacao_browser")
    return {
        "ok": True,
        "sincronizado_em": dados["sincronizado_em"],
        "propostas_encontradas": len(dados["propostas"]),
        **cont,
        "repasses": len(payload.get("repasses", [])),
        "erros": [],
    }


@router.post("/sincronizar-relay")
async def sincronizar_relay(payload: dict, db: DbDep, user: UserDep):
    """
    Recebe os itens BRUTOS que o navegador do usuário buscou na API real do InvestSUS
    (POST .../api/propostas/paginado) e os grava com a mesma regra da sincronização
    do servidor. payload: { items: [...] }
    """
    _pode_sincronizar(user)
    from services.investsus_scraper import sincronizar_investsus_relay

    mid = _municipio_id(user)
    items = payload.get("items", [])
    if not items:
        raise HTTPException(400, "Nenhum item recebido.")
    fundo = await _dados_fundo(db, mid)
    if len(fundo["cnpj"]) != 14:
        raise HTTPException(422, "CNPJ do Fundo Municipal de Saúde não cadastrado para o município.")
    dados = await sincronizar_investsus_relay(items, fundo["cnpj"])
    cont = await aplicar_propostas_federais(dados, mid, db, origem="sincronizacao_relay")
    conferencia = None
    # Captura completa (todos os exercícios, sem página com erro): confere o ERSUS360 com a lista.
    if payload.get("completo") and not dados.get("erros"):
        anos = sorted({int(a) for a in payload.get("anos") or []}, reverse=True)
        conferencia = await registrar_conferencia(db, mid, dados, anos, user.username)
    return {
        "ok": True,
        "sincronizado_em": dados["sincronizado_em"],
        "propostas_encontradas": len(dados["propostas"]),
        **cont,
        "conferencia": conferencia,
        "erros": dados.get("erros", []),
    }


def resumo_lista_investsus(propostas: list[dict]) -> list[dict]:
    """Totais por exercício da LISTA oficial capturada (como o InvestSUS mostra)."""
    por_ano: dict[int, dict] = {}
    for it in propostas:
        ano = int(it.get("exercicio") or 0)
        fase = fed.fase_de(fed.classificar_situacao(it.get("situacao_raw") or ""))
        r = por_ano.setdefault(ano, {"exercicio": ano, "qtd": 0, "valor": 0.0, "qtd_ativas": 0, "valor_ativas": 0.0})
        r["qtd"] += 1
        r["valor"] = round(r["valor"] + float(it.get("valor_global") or 0), 2)
        if fase not in FASES_DESCONSIDERADAS:
            r["qtd_ativas"] += 1
            r["valor_ativas"] = round(r["valor_ativas"] + float(it.get("valor_global") or 0), 2)
    return [por_ano[a] for a in sorted(por_ano, reverse=True)]


def resumo_por_tipo_investsus(propostas: list[dict]) -> dict:
    """Lista oficial capturada → {exercício: {categoria: {qtd, qtd_ativas, valor_ativas, tipos}}},
    na mesma divisão do gráfico do InvestSUS (Incremento MAC / Incremento PAP / Outros tipos)."""
    from services import investsus_tetos as tetos_svc
    saida: dict[str, dict] = {}
    for it in propostas:
        ano = str(int(it.get("exercicio") or 0))
        tipo = it.get("tipo_raw") or ""
        cat = tetos_svc.categoria_investsus(tipo)
        fase = fed.fase_de(fed.classificar_situacao(it.get("situacao_raw") or ""))
        r = saida.setdefault(ano, {}).setdefault(cat, {"qtd": 0, "qtd_ativas": 0, "valor_ativas": 0.0, "tipos": {}})
        r["qtd"] += 1
        r["tipos"][tipo or "-"] = r["tipos"].get(tipo or "-", 0) + 1
        if fase not in FASES_DESCONSIDERADAS:
            r["qtd_ativas"] += 1
            r["valor_ativas"] = round(r["valor_ativas"] + float(it.get("valor_global") or 0), 2)
    return saida


async def registrar_conferencia(db, mid: int, dados: dict, anos: list[int], usuario: str) -> dict:
    numeros = {str(it.get("numero_proposta") or "").strip() for it in dados.get("propostas", [])}
    numeros.discard("")
    res = await conferir_com_investsus(db, mid, numeros, anos)
    res["investsus_por_exercicio"] = resumo_lista_investsus(dados.get("propostas", []))
    res["investsus_por_tipo"] = resumo_por_tipo_investsus(dados.get("propostas", []))
    res["investsus_total"] = len(numeros)
    canceladas = {str(it.get("numero_proposta") or "").strip() for it in dados.get("propostas", [])
                  if fed.fase_de(fed.classificar_situacao(it.get("situacao_raw") or "")) == "cancelada"}
    canceladas.discard("")
    res["investsus_canceladas"] = len(canceladas)
    res["investsus_visiveis"] = len(numeros) - len(canceladas)
    res["usuario"] = usuario
    db.add(SnapshotInvestSUS(municipio_id=mid, origem="conferencia", dados=res))
    await db.commit()
    return res


# ── Exclusão das propostas ocultas ────────────────────────────────────────────
# Ação do administrador do município: apaga do banco as propostas que o InvestSUS não mostra.
# Antes guarda uma cópia (is_snapshots, origem "exclusao") e registra auditoria. Proposta com
# execução financeira lançada (notas, lançamentos, movimentos, documentos) nunca é apagada.

CATEGORIAS_EXCLUSAO = {
    "canceladas": "Canceladas no InvestSUS",
    "nao_encontradas": "Não existem na lista oficial do InvestSUS",
    "fora_periodo": "De exercícios não acompanhados",
}


def _pode_excluir(user: UserOut) -> bool:
    return bool(user.administrador_geral or user.role in ("admin", "superadmin", "administrador_geral"))


async def _candidatas_exclusao(db, mid: int) -> dict[str, list]:
    from models.investsus_execucao import (
        DocumentoExecucao, FichaExecucao, LancamentoExecucao, MovimentoFinanceiro,
    )
    props = (await db.execute(select(PropostaInvestSUS).where(
        PropostaInvestSUS.municipio_id == mid, _filtro_escopo()))).scalars().all()
    acompanhados = set(fed.exercicios_acompanhados())
    cats: dict[str, list] = {k: [] for k in CATEGORIAS_EXCLUSAO}
    for p in props:
        sit = p.situacao_normalizada.value if p.situacao_normalizada else None
        if fed.fase_de(sit) == "cancelada":
            cats["canceladas"].append(p)
        elif p.conferencia_investsus == "nao_encontrada":
            cats["nao_encontradas"].append(p)
        elif p.exercicio is not None and p.exercicio not in acompanhados:
            cats["fora_periodo"].append(p)
    ids = [p.id for ps in cats.values() for p in ps] or [-1]
    fichas = {f.proposta_id: f.id for f in (await db.execute(
        select(FichaExecucao).where(FichaExecucao.proposta_id.in_(ids)))).scalars()}
    fids = list(fichas.values()) or [-1]
    com_exec = set()
    for modelo in (LancamentoExecucao, MovimentoFinanceiro, DocumentoExecucao):
        com_exec |= set((await db.execute(select(modelo.ficha_id).where(modelo.ficha_id.in_(fids)))).scalars())
    bloqueadas = {pid for pid, fid in fichas.items() if fid in com_exec}
    return {k: [(p, p.id in bloqueadas) for p in ps] for k, ps in cats.items()}


@router.get("/exclusao")
async def previa_exclusao(db: DbDep, user: UserDep):
    """Prévia: o que seria apagado em cada categoria."""
    mid = _municipio_id(user)
    cats = await _candidatas_exclusao(db, mid)
    return {
        "pode_excluir": _pode_excluir(user),
        "categorias": [{
            "chave": k, "rotulo": CATEGORIAS_EXCLUSAO[k], "qtd": len(itens),
            "valor_indicado": round(sum(p.valor_indicado or 0 for p, _ in itens), 2),
            "bloqueadas": sum(1 for _, b in itens if b),
            "propostas": [{"id": p.id, "numero_proposta": p.numero_proposta, "exercicio": p.exercicio,
                           "objeto": p.objeto, "situacao": p.situacao_original, "valor_indicado": p.valor_indicado,
                           "bloqueada": b} for p, b in itens],
        } for k, itens in cats.items()],
    }


class ExclusaoBody(BaseModel):
    categorias: list[str]
    confirmacao: str


@router.post("/exclusao")
async def excluir_ocultas(body: ExclusaoBody, db: DbDep, user: UserDep):
    from models.investsus_execucao import AcaoExecucao, AuditoriaExecucao, FichaExecucao
    from tenancy.auditoria import registrar_auditoria

    if not _pode_excluir(user):
        raise HTTPException(403, "Somente o administrador do município exclui propostas do banco.")
    if body.confirmacao.strip().upper() != "EXCLUIR":
        raise HTTPException(422, "Digite EXCLUIR para confirmar.")
    invalidas = set(body.categorias) - set(CATEGORIAS_EXCLUSAO)
    if invalidas or not body.categorias:
        raise HTTPException(422, "Escolha ao menos uma categoria válida.")
    mid = _municipio_id(user)
    cats = await _candidatas_exclusao(db, mid)
    alvo = [p for k in body.categorias for p, bloq in cats[k] if not bloq]
    mantidas = [p.numero_proposta for k in body.categorias for p, bloq in cats[k] if bloq]
    if not alvo:
        return {"excluidas": 0, "mantidas_com_execucao": mantidas, "numeros": []}
    ids = [p.id for p in alvo]
    completas = (await db.execute(select(PropostaInvestSUS).options(
        selectinload(PropostaInvestSUS.programa), selectinload(PropostaInvestSUS.parlamentar),
        selectinload(PropostaInvestSUS.alertas_investsus)).where(PropostaInvestSUS.id.in_(ids)))).scalars().all()
    copia = []
    for p in completas:
        d = _prop_dict(p)
        d.pop("payload_original", None)
        copia.append(d)
    db.add(SnapshotInvestSUS(municipio_id=mid, origem="exclusao", dados={
        "usuario": user.username, "categorias": body.categorias, "excluido_em": datetime.utcnow().isoformat(),
        "propostas": copia}))
    # ficha de execução só com o plano convertido (sem lançamentos): sai junto
    fichas = (await db.execute(select(FichaExecucao).where(FichaExecucao.proposta_id.in_(ids)))).scalars().all()
    for f in fichas:
        for modelo in (AcaoExecucao, AuditoriaExecucao):
            for r in (await db.execute(select(modelo).where(modelo.ficha_id == f.id))).scalars():
                await db.delete(r)
        await db.delete(f)
    await db.flush()
    props = (await db.execute(select(PropostaInvestSUS).where(PropostaInvestSUS.id.in_(ids)).options(
        selectinload(PropostaInvestSUS.historico), selectinload(PropostaInvestSUS.unidades),
        selectinload(PropostaInvestSUS.planos_trabalho).selectinload(PlanoTrabalho.acoes),
        selectinload(PropostaInvestSUS.naturezas_despesa), selectinload(PropostaInvestSUS.pareceres),
        selectinload(PropostaInvestSUS.pagamentos_investsus), selectinload(PropostaInvestSUS.alertas_investsus),
        selectinload(PropostaInvestSUS.documentos_investsus), selectinload(PropostaInvestSUS.atualizacoes)))).scalars().all()
    for p in props:
        await db.delete(p)
    await db.commit()
    await registrar_auditoria(db, "INVESTSUS_EXCLUSAO_PROPOSTAS", usuario=user, tabela="is_propostas",
                              detalhe=f"{len(ids)} proposta(s) excluída(s) ({', '.join(body.categorias)}): "
                                      + ", ".join(p["numero_proposta"] for p in copia)[:1500])
    return {"excluidas": len(ids), "mantidas_com_execucao": mantidas,
            "numeros": [p["numero_proposta"] for p in copia]}


@router.get("/conferencia")
async def conferencia_investsus(db: DbDep, user: UserDep):
    """Última conferência ERSUS360 × lista oficial do InvestSUS e propostas não encontradas."""
    mid = _municipio_id(user)
    snap = (await db.execute(select(SnapshotInvestSUS).where(
        SnapshotInvestSUS.municipio_id == mid, SnapshotInvestSUS.origem == "conferencia")
        .order_by(SnapshotInvestSUS.id.desc()).limit(1))).scalar_one_or_none()
    ausentes = (await db.execute(select(PropostaInvestSUS).where(
        PropostaInvestSUS.municipio_id == mid, _filtro_escopo(),
        PropostaInvestSUS.conferencia_investsus == "nao_encontrada", _filtro_periodo())
        .order_by(PropostaInvestSUS.exercicio.desc()))).scalars().all()
    ersus = (await db.execute(select(PropostaInvestSUS.exercicio, func.count(PropostaInvestSUS.id),
                                     func.coalesce(func.sum(PropostaInvestSUS.valor_indicado), 0.0))
                              .where(PropostaInvestSUS.municipio_id == mid, _filtro_escopo(), _filtro_periodo(),
                                     or_(PropostaInvestSUS.conferencia_investsus.is_(None),
                                         PropostaInvestSUS.conferencia_investsus != "nao_encontrada"))
                              .group_by(PropostaInvestSUS.exercicio))).all()
    return {
        "ultima": snap.dados if snap else None,
        "ersus_por_exercicio": [{"exercicio": a, "qtd": q, "valor": round(float(v), 2)}
                                for a, q, v in sorted(ersus, key=lambda x: -(x[0] or 0))],
        "nao_encontradas": [{"id": p.id, "numero_proposta": p.numero_proposta, "exercicio": p.exercicio,
                             "objeto": p.objeto, "valor_indicado": p.valor_indicado, "fonte_dado": p.fonte_dado,
                             "situacao": p.situacao_original} for p in ausentes],
        "exercicios_acompanhados": fed.exercicios_acompanhados(),
        "fora_periodo": await _fora_do_periodo(db, mid),
    }


# ── Detalhe da proposta (tela "Visualizar" do InvestSUS) ──────────────────────
# O navegador do usuário (sessão gov.br) busca cadastro, pareceres, repasses, anexos e
# planos de trabalho de cada proposta e envia aqui. Grava nas seções da proposta do
# município da sessão, sem duplicar (chaves oficiais) e sem tocar nos campos internos
# (resposta de diligência, execução municipal, DigiSUS já preenchido, prioridade...).

_FONTE_REPASSE = "InvestSUS"


async def _parlamentar(db, nome: str | None, tipo: str | None) -> Parlamentar | None:
    if not nome:
        return None
    p = (await db.execute(select(Parlamentar).where(Parlamentar.nome == nome[:200]))).scalars().first()
    if not p:
        cargo = "Bancada" if "BANCADA" in nome.upper() else ("Comissão" if "COMISS" in nome.upper() else None)
        p = Parlamentar(nome=nome[:200], cargo=cargo, identificacao_rp=(tipo or None) and tipo[:30])
        db.add(p)
        await db.flush()
    return p


async def _em_uso_na_execucao(db, coluna, ids: list[int]) -> set[int]:
    """Ids de ação/natureza oficiais já levados para a Execução financeira (não podem ser apagados)."""
    from models.investsus_execucao import AcaoExecucao
    if not ids:
        return set()
    return set((await db.execute(select(coluna).where(coluna.in_(ids)))).scalars().all())


async def _retirar(db, itens: list, coluna, zerar) -> int:
    """Tira o que o InvestSUS não mostra mais. O que está na Execução fica, com valor zerado."""
    em_uso = await _em_uso_na_execucao(db, coluna, [i.id for i in itens])
    for i in itens:
        if i.id in em_uso:
            zerar(i)
        else:
            await db.delete(i)
    return len(itens)


def _zerar_acao(a) -> None:
    a.valor = 0.0
    a.situacao_execucao = "cancelada"


def _zerar_natureza(n) -> None:
    n.valor_previsto = 0.0


async def aplicar_detalhes(db, mid: int, cnpj_fundo: str, detalhes: list[dict], usuario: str) -> dict:
    from services.investsus_detalhe import normalizar_detalhe

    cont = {"propostas": 0, "nao_encontradas": 0, "outro_cnpj": 0, "classificadas": 0,
            "pareceres_novos": 0, "repasses_novos": 0, "unidades": 0, "planos": 0,
            "metas": 0, "naturezas": 0, "anexos_novos": 0, "alertas": 0, "retirados": 0}
    for det in detalhes:
        d = normalizar_detalhe(det, cnpj_fundo)
        if not d["numero"]:
            continue
        if not d["cnpj_ok"]:
            cont["outro_cnpj"] += 1
            continue
        prop = (await db.execute(select(PropostaInvestSUS).where(
            PropostaInvestSUS.municipio_id == mid, PropostaInvestSUS.numero_proposta == d["numero"],
        ))).scalar_one_or_none()
        if not prop:
            cont["nao_encontradas"] += 1
            continue
        cont["propostas"] += 1

        # Dados da proposta (oficiais)
        for campo, valor in d["proposta"].items():
            if campo in ("programa_trabalho", "situacao_interna_ms") or valor in (None, "", 0, 0.0):
                continue
            setattr(prop, campo, valor)
        if d["tem_cadastro"] and not prop.entidade_cnpj:
            prop.entidade_cnpj = _formatar_cnpj(somente_14(cnpj_fundo))

        # Modalidade federal: o tipo da emenda informado pelo InvestSUS prevalece
        if d["modalidade"] in fed.MODALIDADES_VALIDAS and d["modalidade"] != fed.MODALIDADE_A_CLASSIFICAR:
            if prop.modalidade != d["modalidade"]:
                cont["classificadas"] += 1
            prop.modalidade = d["modalidade"]
            prop.tipo_emenda = TipoEmenda(fed.tipo_emenda_de_modalidade(d["modalidade"]))
        emendas = [e for e in d["emendas"] if e["numero_emenda"]]
        if emendas:
            prop.numero_emenda = ", ".join(dict.fromkeys(e["numero_emenda"] for e in emendas))[:100]
            parl = await _parlamentar(db, emendas[0]["parlamentar"], emendas[0]["tipo_emenda"])
            if parl:
                prop.parlamentar_id = parl.id

        # DigiSUS / PAS — só preenche o que estiver vazio (campo de acompanhamento interno)
        for campo, valor in d["digisus"].items():
            if valor and not getattr(prop, campo):
                setattr(prop, campo, valor)

        # Estabelecimentos (CNES)
        unidades_por_cnes: dict[str, UnidadeBeneficiada] = {}
        existentes = (await db.execute(select(UnidadeBeneficiada).where(
            UnidadeBeneficiada.proposta_id == prop.id))).scalars().all()
        for u in existentes:
            if u.cnes:
                unidades_por_cnes[u.cnes] = u
        for u in d["unidades"]:
            if not u["cnes"]:
                continue
            reg = unidades_por_cnes.get(u["cnes"])
            if not reg:
                reg = UnidadeBeneficiada(proposta_id=prop.id, cnes=u["cnes"][:10])
                db.add(reg)
                unidades_por_cnes[u["cnes"]] = reg
            reg.nome_estabelecimento = u["nome"] or reg.nome_estabelecimento
            reg.valor_destinado = u["valor"]
            reg.objeto_destinado = reg.objeto_destinado or prop.objeto
            cont["unidades"] += 1
        await db.flush()

        # Planos de trabalho, metas (ações/serviços) e naturezas de despesa.
        # O plano gravado espelha o último plano lido: quando o plano é editado no InvestSUS as metas
        # ganham ids novos, e as antigas apareciam duplicadas. Só se apaga com a leitura completa.
        from models.investsus_execucao import AcaoExecucao
        ids_cadastro = {str(u["id_plano"]) for u in d["unidades"] if u.get("id_plano")}
        completo = d["tem_cadastro"] and ids_cadastro == {pl["id_externo"] for pl in d["planos"]}
        if completo:
            antigos = (await db.execute(select(PlanoTrabalho).options(selectinload(PlanoTrabalho.acoes)).where(
                PlanoTrabalho.proposta_id == prop.id, PlanoTrabalho.id_externo.is_not(None),
                PlanoTrabalho.id_externo.not_in(ids_cadastro or {""})))).scalars().all()
            for velho in antigos:
                cont["retirados"] += await _retirar(db, list(velho.acoes), AcaoExecucao.acao_servico_id, _zerar_acao)
                await db.flush()
                if not (await db.execute(select(AcaoServico.id).where(AcaoServico.plano_id == velho.id))).first():
                    await db.delete(velho)
        for pl in d["planos"]:
            plano = (await db.execute(select(PlanoTrabalho).where(
                PlanoTrabalho.proposta_id == prop.id, PlanoTrabalho.id_externo == pl["id_externo"]))).scalar_one_or_none()
            if not plano:
                plano = PlanoTrabalho(proposta_id=prop.id, id_externo=pl["id_externo"], responsavel="InvestSUS")
                db.add(plano)
            unidade = unidades_por_cnes.get(pl["cnes"] or "")
            plano.unidade_id = unidade.id if unidade else plano.unidade_id
            plano.valor_indicado = pl["valor"]
            plano.objeto = prop.objeto
            plano.justificativa = pl["justificativa"]
            plano.situacao = prop.situacao_original
            plano.payload_original = pl["raw"]
            await db.flush()
            cont["planos"] += 1
            for m in pl["metas"]:
                acao = (await db.execute(select(AcaoServico).where(
                    AcaoServico.plano_id == plano.id, AcaoServico.id_externo == m["id_externo"]))).scalar_one_or_none()
                if not acao:
                    acao = AcaoServico(plano_id=plano.id, id_externo=m["id_externo"], descricao=m["descricao"])
                    db.add(acao)
                # só os campos oficiais; execução/resultado ficam com o município
                acao.descricao = m["descricao"]
                acao.categoria = (m["categoria"] or "")[:100] or None
                acao.meta_qualitativa = m["caminho"]
                acao.valor = m["valor"]
                cont["metas"] += 1
            vigentes = {m["id_externo"] for m in pl["metas"]}
            sobras = (await db.execute(select(AcaoServico).where(
                AcaoServico.plano_id == plano.id, AcaoServico.id_externo.is_not(None),
                AcaoServico.id_externo.not_in(vigentes or {""})))).scalars().all()
            cont["retirados"] += await _retirar(db, list(sobras), AcaoExecucao.acao_servico_id, _zerar_acao)
        # Naturezas: um plano por estabelecimento, e a mesma natureza pode aparecer em vários.
        # O previsto da proposta é a SOMA dos planos (antes o último plano sobrescrevia os demais).
        soma_nat: dict[str, dict] = {}
        for pl in d["planos"]:
            for n in pl["naturezas"]:
                acc = soma_nat.setdefault(n["codigo"][:20], {"descricao": n["descricao"], "valor": 0.0})
                acc["valor"] += n["valor"] or 0
                acc["descricao"] = acc["descricao"] or n["descricao"]
        for codigo, n in soma_nat.items():
            nat = (await db.execute(select(NaturezaDespesa).where(
                NaturezaDespesa.proposta_id == prop.id, NaturezaDespesa.codigo == codigo))).scalars().first()
            if not nat:
                nat = NaturezaDespesa(proposta_id=prop.id, codigo=codigo)
                db.add(nat)
            nat.descricao = n["descricao"] or nat.descricao
            nat.valor_previsto = round(n["valor"], 2)
            cont["naturezas"] += 1
        if completo and d["planos"]:
            sobras = (await db.execute(select(NaturezaDespesa).where(
                NaturezaDespesa.proposta_id == prop.id, NaturezaDespesa.codigo.not_in(set(soma_nat) or {""})))).scalars().all()
            cont["retirados"] += await _retirar(db, list(sobras), AcaoExecucao.natureza_id, _zerar_natureza)
        await db.flush()

        # Pareceres e diligências (chave: idParecer do InvestSUS)
        novos_dilig = []
        for p in d["pareceres"]:
            reg = None
            if p["numero_parecer"]:
                reg = (await db.execute(select(Parecer).where(
                    Parecer.proposta_id == prop.id, Parecer.numero_parecer == p["numero_parecer"]))).scalar_one_or_none()
            if not reg:
                reg = Parecer(proposta_id=prop.id, numero_parecer=p["numero_parecer"])
                db.add(reg)
                cont["pareceres_novos"] += 1
                if p["eh_diligencia"]:
                    novos_dilig.append(p)
            reg.area_responsavel = p["area_responsavel"]
            reg.sigla_area = p["sigla_area"]
            reg.data_parecer = p["data_parecer"]
            reg.tipo = TipoParecer(p["tipo"])
            reg.resultado = ResultadoParecer(p["resultado"])
            reg.eh_diligencia = p["eh_diligencia"]
            reg.texto = p["texto"]

        # Diligência em aberto = a diligência é o parecer mais recente da proposta
        datas = [p["data_parecer"] for p in d["pareceres"] if p["data_parecer"]]
        mais_recente = max(datas) if datas else None
        for p in novos_dilig:
            if p["data_parecer"] and p["data_parecer"] == mais_recente:
                cont["alertas"] += await _registrar_alertas(db, prop, mid, [{
                    "tipo_alerta": "nova_diligencia", "nivel": "urgente",
                    "titulo": f"Nova diligência na proposta {prop.numero_proposta}",
                    "descricao": f"{p['area_responsavel'] or 'Ministério da Saúde'} emitiu diligência em "
                                 f"{p['data_parecer'].strftime('%d/%m/%Y')}. Responder no InvestSUS e registrar a resposta aqui.",
                }])

        # Repasses (chave: ordem bancária)
        if d["repasses"]:
            for r in d["repasses"]:
                reg = None
                if r["ordem_bancaria"]:
                    reg = (await db.execute(select(PagamentoInvestSUS).where(
                        PagamentoInvestSUS.proposta_id == prop.id,
                        PagamentoInvestSUS.ordem_bancaria == r["ordem_bancaria"]))).scalar_one_or_none()
                if not reg:
                    reg = PagamentoInvestSUS(proposta_id=prop.id, ordem_bancaria=r["ordem_bancaria"])
                    db.add(reg)
                    cont["repasses_novos"] += 1
                reg.data_pagamento = r["data_pagamento"]
                reg.valor = r["valor"]
                reg.fonte_oficial = _FONTE_REPASSE
                reg.situacao = r["situacao"]
                reg.numero_processo = r["numero_processo"]
                if r["numero_processo"]:
                    prop.numero_processo = r["numero_processo"]
            await db.flush()
            total = (await db.execute(select(func.coalesce(func.sum(PagamentoInvestSUS.valor), 0.0)).where(
                PagamentoInvestSUS.proposta_id == prop.id,
                PagamentoInvestSUS.fonte_oficial == _FONTE_REPASSE))).scalar()
            prop.valor_pago = float(total or 0)

        # Anexos (registro do documento; o arquivo continua no InvestSUS)
        for a in d["anexos"]:
            reg = (await db.execute(select(DocumentoInvestSUS).where(
                DocumentoInvestSUS.proposta_id == prop.id,
                DocumentoInvestSUS.id_externo == a["id_externo"]))).scalar_one_or_none()
            if not reg:
                db.add(DocumentoInvestSUS(proposta_id=prop.id, id_externo=a["id_externo"], nome=a["nome"],
                                          tipo=a["tipo"], caminho=None, enviado_por="InvestSUS"))
                cont["anexos_novos"] += 1

        prop.ultima_consulta_investsus = date.today()
        prop.atualizado_por = f"detalhe_investsus:{usuario}"[:100]
        await db.flush()

    await db.commit()
    return cont


def somente_14(cnpj: str) -> str:
    return "".join(c for c in str(cnpj or "") if c.isdigit())


@router.post("/sincronizar-detalhes")
async def sincronizar_detalhes(payload: dict, db: DbDep, user: UserDep):
    """
    Recebe o detalhe BRUTO de propostas buscado pelo navegador na API do InvestSUS:
    { detalhes: [{numero, cadastro, pareceres, repasses, anexos, planos}] } (até 30 por envio).
    """
    _pode_sincronizar(user)
    mid = _municipio_id(user)
    detalhes = payload.get("detalhes") or []
    if not isinstance(detalhes, list) or not detalhes:
        raise HTTPException(400, "Nenhum detalhe recebido.")
    if len(detalhes) > 30:
        raise HTTPException(413, "Envie no máximo 30 propostas por vez.")
    fundo = await _dados_fundo(db, mid)
    if len(fundo["cnpj"]) != 14:
        raise HTTPException(422, "CNPJ do Fundo Municipal de Saúde não cadastrado para o município.")
    return {"ok": True, **await aplicar_detalhes(db, mid, fundo["cnpj"], detalhes, user.nome or "usuario")}


# ── Snapshot do portal InvestSUS (capturado via bookmarklet) ──────────────────

@router.post("/snapshot")
async def salvar_snapshot(payload: dict, db: DbDep, user: UserDep):
    """Salva snapshot dos dados capturados do portal InvestSUS via bookmarklet."""
    from models.investsus import SnapshotInvestSUS
    mid = _municipio_id(user)
    snap = SnapshotInvestSUS(
        municipio_id=mid,
        dados=payload,
        origem=payload.get("origem", "bookmarklet"),
    )
    db.add(snap)
    await db.commit()
    await db.refresh(snap)
    return {"ok": True, "id": snap.id, "capturado_em": snap.capturado_em.isoformat()}


@router.get("/snapshot")
async def get_snapshot(db: DbDep, user: UserDep):
    """Retorna o snapshot mais recente do portal InvestSUS."""
    from models.investsus import SnapshotInvestSUS
    from sqlalchemy import desc
    mid = _municipio_id(user)
    result = await db.execute(
        select(SnapshotInvestSUS)
        .where(SnapshotInvestSUS.municipio_id == mid)
        .order_by(desc(SnapshotInvestSUS.capturado_em))
        .limit(1)
    )
    snap = result.scalar_one_or_none()
    if not snap:
        return None
    return {
        "id": snap.id,
        "capturado_em": snap.capturado_em.isoformat(),
        "origem": snap.origem,
        "dados": snap.dados,
    }


# ── Tetos municipais de emendas (PAP/MAC) — planilhas oficiais do FNS ─────────
# Regras e leitura: services/investsus_tetos.py. Valores só vêm da planilha oficial;
# sem leitura bem-sucedida o teto fica "não disponível" (nunca estimado).

def _teto_registro(t) -> dict:
    return {c: getattr(t, c) for c in ("categoria", "valor", "situacao", "documento", "url_planilha",
                                       "url_pagina", "data_publicacao", "arquivo_modificado_em",
                                       "detalhes", "erro", "consultado_em", "consultado_por")}


@router.get("/tetos")
async def tetos_municipais(db: DbDep, user: UserDep, exercicio: int = Query(None)):
    """Teto oficial, comprometido e saldo remanescente por categoria (individual/coletiva × PAP/MAC)
    e recursos de programação do exercício."""
    from models.investsus import TetoMunicipalInvestSUS
    from services import investsus_tetos as tetos_svc
    mid = _municipio_id(user)
    ano = exercicio or tetos_svc.EXERCICIO_PADRAO
    regs = (await db.execute(select(TetoMunicipalInvestSUS).where(
        TetoMunicipalInvestSUS.municipio_id == mid, TetoMunicipalInvestSUS.exercicio == ano))).scalars().all()
    props = (await db.execute(
        select(PropostaInvestSUS).options(selectinload(PropostaInvestSUS.programa),
                                          selectinload(PropostaInvestSUS.historico))
        .where(PropostaInvestSUS.municipio_id == mid, _filtro_escopo(), _filtro_na_lista_oficial()))).scalars().all()
    from models.investsus import LimiteProgramaInvestSUS
    lims = (await db.execute(select(LimiteProgramaInvestSUS).where(
        LimiteProgramaInvestSUS.municipio_id == mid, LimiteProgramaInvestSUS.exercicio == ano))).scalars().all()
    painel = tetos_svc.montar_painel({t.categoria: _teto_registro(t) for t in regs}, props, _modalidade_de, ano,
                                     {lm.programa: _limite_programa_registro(lm) for lm in lims})
    limites_isus = await _limites_investsus(db, mid, ano)
    from services import investsus_limites as lim_svc
    lim_svc.aplicar_conferencia(painel, {x["categoria"]: x for x in limites_isus if x["categoria"]})
    lim_svc.aplicar_programas(painel, limites_isus)
    painel["limites_investsus"] = limites_isus
    consultas = [t.consultado_em for t in regs if t.consultado_em]
    painel["ultima_consulta"] = max(consultas).isoformat() if consultas else None
    # Exercícios com planilha oficial cadastrada + exercícios das propostas do município
    # (ex.: 2025 sem planilha → teto "não disponível", mas o utilizado aparece).
    painel["exercicios_disponiveis"] = sorted(set(tetos_svc.FONTES) | {p.exercicio for p in props if p.exercicio})
    painel["exercicios_com_teto_oficial"] = sorted(tetos_svc.FONTES)
    _anexar_historico_programas(painel, props)
    painel["sincronizacao"] = await _estado_sincronizacao(db, mid, props, ano)
    return painel


def _anexar_historico_programas(painel: dict, props) -> None:
    """Histórico de situação de cada proposta de programa (para a tabela gerencial)."""
    por_id = {p.id: p for p in props}
    for g in painel.get("programacao", {}).get("programas", []):
        for linha in g["propostas"] + g.get("excluidas", []):
            p = por_id.get(linha["id"])
            linha["historico"] = [{
                "data": h.data_evento.isoformat() if h.data_evento else None,
                "anterior": h.situacao_anterior, "nova": h.situacao_nova,
                "origem": h.origem, "observacao": h.observacao,
            } for h in sorted(getattr(p, "historico", None) or [], key=lambda h: h.data_evento or datetime.min,
                              reverse=True)]


async def _estado_sincronizacao(db, mid: int, props, ano: int) -> dict:
    """Última sincronização com a lista oficial e conferência por categoria do InvestSUS
    (Incremento MAC / Incremento PAP / Outros tipos) no exercício."""
    from services import investsus_tetos as tetos_svc
    consultas = [p.ultima_consulta_investsus for p in props if p.ultima_consulta_investsus]
    snap = (await db.execute(select(SnapshotInvestSUS).where(
        SnapshotInvestSUS.municipio_id == mid, SnapshotInvestSUS.origem == "conferencia")
        .order_by(SnapshotInvestSUS.id.desc()).limit(1))).scalar_one_or_none()
    ersus: dict[str, dict] = {}
    sem_tipo = 0
    for p in props:
        if p.exercicio != ano:
            continue
        tipo = tetos_svc.tipo_oficial(p)["tipo_proposta"]
        if tipo is None:
            sem_tipo += 1
        cat = tetos_svc.categoria_investsus(tipo)
        sit = p.situacao_normalizada.value if p.situacao_normalizada else None
        r = ersus.setdefault(cat, {"qtd": 0, "qtd_ativas": 0, "valor_ativas": 0.0})
        r["qtd"] += 1
        if fed.fase_de(sit) not in FASES_DESCONSIDERADAS:
            r["qtd_ativas"] += 1
            r["valor_ativas"] = round(r["valor_ativas"] + float(p.valor_proposta or p.valor_indicado or 0), 2)
    investsus = None
    if snap and isinstance(snap.dados, dict):
        investsus = (snap.dados.get("investsus_por_tipo") or {}).get(str(ano))
    return {
        "ultima_consulta_investsus": max(consultas).isoformat() if consultas else None,
        "ultima_conferencia": ({"capturado_em": snap.capturado_em.isoformat(),
                                "usuario": (snap.dados or {}).get("usuario"),
                                "investsus_total": (snap.dados or {}).get("investsus_total")} if snap else None),
        "conferencia_tipos": {"exercicio": ano, "ersus": ersus, "investsus": investsus,
                              "ersus_sem_tipo_oficial": sem_tipo},
    }


def _limite_programa_registro(lm) -> dict:
    return {"programa": lm.programa, "valor": lm.valor, "documento": lm.documento, "url": lm.url,
            "observacao": lm.observacao, "registrado_por": lm.registrado_por,
            "registrado_em": lm.registrado_em.isoformat() if lm.registrado_em else None}


@router.post("/tetos/programas/limite")
async def registrar_limite_programa(db: DbDep, user: UserDep, body: dict = Body(...)):
    """Registra o valor máximo autorizado de um recurso de programa (exercício × programa),
    sempre com a referência oficial (portaria/edital ou tela do InvestSUS). O valor anterior
    não é apagado: vai para o histórico do registro."""
    from models.investsus import LimiteProgramaInvestSUS
    from services import investsus_tetos as tetos_svc
    _pode_sincronizar(user)
    mid = _municipio_id(user)
    programa = str(body.get("programa") or "").strip()[:200]
    documento = str(body.get("documento") or "").strip()[:300]
    try:
        exercicio = int(body.get("exercicio"))
        valor = round(float(body.get("valor")), 2)
    except (TypeError, ValueError):
        raise HTTPException(422, "Informe exercício e valor numérico")
    if not programa or not documento:
        raise HTTPException(422, "Informe o programa e a referência oficial (portaria/edital ou tela do InvestSUS)")
    if valor <= 0:
        raise HTTPException(422, "O valor máximo autorizado deve ser maior que zero")
    chave = tetos_svc.chave_programa(programa)
    existentes = (await db.execute(select(LimiteProgramaInvestSUS).where(
        LimiteProgramaInvestSUS.municipio_id == mid, LimiteProgramaInvestSUS.exercicio == exercicio))).scalars().all()
    lm = next((x for x in existentes if tetos_svc.chave_programa(x.programa) == chave), None)
    if lm is None:
        lm = LimiteProgramaInvestSUS(municipio_id=mid, exercicio=exercicio, programa=programa, historico=[])
        db.add(lm)
    else:
        lm.historico = [*(lm.historico or []), _limite_programa_registro(lm)]
    lm.valor = valor
    lm.documento = documento
    lm.url = (str(body.get("url") or "").strip()[:500]) or None
    lm.observacao = (str(body.get("observacao") or "").strip()) or None
    lm.registrado_em = datetime.utcnow()
    lm.registrado_por = user.nome
    await db.commit()
    return {"ok": True, **_limite_programa_registro(lm), "exercicio": exercicio}


# ── Tela "Limites" do InvestSUS (8 tipos de limite por exercício) ─────────────
# Capturada pelo navegador do usuário logado no gov.br (mesmo relay das propostas):
# GET /corporativo/entidades/tipo-limites e /corporativo/entidades/{cnpj}/limites.
# Regras e mapeamento: services/investsus_limites.py.

def _limite_isus_registro(r) -> dict:
    return {"tipo_id": r.tipo_id, "descricao": r.descricao, "categoria": r.categoria,
            "tipo_limite": r.tipo_limite, "limite": r.limite, "valor_indicado": r.valor_indicado,
            "limite_a_indicar": r.limite_a_indicar, "linhas": r.linhas or [],
            "capturado_em": r.capturado_em.isoformat() if r.capturado_em else None,
            "capturado_por": r.capturado_por}


async def _limites_investsus(db, mid: int, ano: int) -> list[dict]:
    from models.investsus import LimiteInvestSUS
    from services import investsus_limites as lim_svc
    regs = (await db.execute(select(LimiteInvestSUS).where(
        LimiteInvestSUS.municipio_id == mid, LimiteInvestSUS.exercicio == ano))).scalars().all()
    out = [_limite_isus_registro(r) for r in regs]
    for x in out:
        x["area"] = lim_svc.area_do_tipo(x["descricao"])
    return sorted(out, key=lambda x: (lim_svc.ordem(x["descricao"]), x["descricao"]))


@router.get("/limites")
async def limites_investsus(db: DbDep, user: UserDep, exercicio: int = Query(None)):
    """Os tipos de limite da tela Limites do InvestSUS, como capturados (Limite · Valor Indicado ·
    Limite a Indicar). Sem captura, a lista vem vazia — nada é estimado."""
    from services import investsus_tetos as tetos_svc
    mid = _municipio_id(user)
    ano = exercicio or tetos_svc.EXERCICIO_PADRAO
    tipos = await _limites_investsus(db, mid, ano)
    capt = [t["capturado_em"] for t in tipos if t["capturado_em"]]
    return {"exercicio": ano, "tipos": tipos, "ultima_captura": max(capt) if capt else None}


@router.post("/limites/sincronizar")
async def sincronizar_limites_investsus(db: DbDep, user: UserDep, body: dict = Body(...)):
    """Recebe do navegador a tela Limites do InvestSUS de um exercício:
    {exercicio, tipos: [{id, descricao, linhas: [resposta bruta de /entidades/{cnpj}/limites]}]}.
    Cada tipo substitui a captura anterior, que vai para o histórico."""
    from models.investsus import LimiteInvestSUS
    from services import investsus_limites as lim_svc
    _pode_sincronizar(user)
    mid = _municipio_id(user)
    try:
        exercicio = int(body.get("exercicio"))
    except (TypeError, ValueError):
        raise HTTPException(422, "Informe o exercício")
    tipos = body.get("tipos")
    if not isinstance(tipos, list) or not tipos:
        raise HTTPException(422, "Nenhum tipo de limite recebido do InvestSUS")
    existentes = {lim_svc.normalizar(r.descricao): r for r in (await db.execute(select(LimiteInvestSUS).where(
        LimiteInvestSUS.municipio_id == mid, LimiteInvestSUS.exercicio == exercicio))).scalars().all()}
    agora = datetime.utcnow()
    gravados = 0
    for t in tipos[:50]:
        if not isinstance(t, dict) or not str(t.get("descricao") or "").strip():
            continue
        linhas = t.get("linhas") if isinstance(t.get("linhas"), list) else []
        m = lim_svc.montar_tipo(t.get("id"), str(t["descricao"])[:300], linhas[:500])
        r = existentes.get(lim_svc.normalizar(m["descricao"]))
        if r is None:
            r = LimiteInvestSUS(municipio_id=mid, exercicio=exercicio, descricao=m["descricao"], historico=[])
            db.add(r)
        else:
            ant = _limite_isus_registro(r)
            ant.pop("linhas", None)
            r.historico = [*(r.historico or []), ant][-20:]
        r.tipo_id = m["tipo_id"]
        r.categoria = m["categoria"]
        r.tipo_limite = m["tipo_limite"]
        r.limite = m["limite"]
        r.valor_indicado = m["valor_indicado"]
        r.limite_a_indicar = m["limite_a_indicar"]
        r.linhas = m["linhas"]
        r.capturado_em = agora
        r.capturado_por = user.nome
        gravados += 1
    await db.commit()
    return {"ok": True, "exercicio": exercicio, "tipos_gravados": gravados}


@router.post("/tetos/atualizar")
async def atualizar_tetos_municipais(db: DbDep, user: UserDep, exercicio: int = Query(None)):
    """Baixa as planilhas oficiais do FNS e grava o teto do município da sessão."""
    from models.investsus import TetoMunicipalInvestSUS
    from services import investsus_tetos as tetos_svc
    _pode_sincronizar(user)
    mid = _municipio_id(user)
    ano = exercicio or tetos_svc.EXERCICIO_PADRAO
    if not tetos_svc.fontes_do_exercicio(ano):
        raise HTTPException(404, f"Sem planilhas oficiais cadastradas para o exercício {ano}")
    fundo = await _dados_fundo(db, mid)
    resultados = await tetos_svc.consultar_tetos(fundo["ibge"], ano)
    agora = datetime.utcnow()
    for r in resultados:
        t = (await db.execute(select(TetoMunicipalInvestSUS).where(
            TetoMunicipalInvestSUS.municipio_id == mid, TetoMunicipalInvestSUS.exercicio == ano,
            TetoMunicipalInvestSUS.categoria == r["categoria"]))).scalar_one_or_none()
        if t is None:
            t = TetoMunicipalInvestSUS(municipio_id=mid, exercicio=ano, categoria=r["categoria"])
            db.add(t)
        elif r["valor"] is None and t.valor is not None:
            # Falha de leitura não apaga o último valor oficial lido: registra o erro e mantém o dado.
            t.erro = r["erro"]
            continue
        for campo in ("valor", "situacao", "documento", "url_planilha", "url_pagina", "data_publicacao",
                      "arquivo_modificado_em", "hash_sha256", "detalhes", "erro"):
            setattr(t, campo, r.get(campo))
        t.consultado_em = agora
        t.consultado_por = user.nome
    await db.commit()
    return {"ok": True, "exercicio": ano, "consultado_em": agora.isoformat(),
            "resultados": [{"categoria": r["categoria"], "situacao": r["situacao"], "valor": r["valor"],
                            "erro": r["erro"]} for r in resultados]}
