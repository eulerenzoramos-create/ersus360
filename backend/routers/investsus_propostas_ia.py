"""
Router: /api/investsus/propostas-ia — Agente Especialista em Propostas e Captação de Recursos do SUS.

  GET  /oportunidades                         limites, elegibilidade, prazos e novidades do DOU
  GET  /{proposta_id}                         elaboração + diagnóstico + regra
  POST /{proposta_id}/gerar                   elabora com IA (segundo plano; consultar o GET até sair de "gerando")
  PUT  /{proposta_id}                         edição humana (campos, metas, plano, declarações, documentos)
  POST /{proposta_id}/validar                 validação técnica e financeira (sem IA)
  POST /{proposta_id}/aprovar | /reabrir      aprovação humana obrigatória
  POST /{proposta_id}/diligencia              análise e minuta de resposta (IA)
  GET  /{proposta_id}/versoes[/{versao}]      histórico
  GET  /{proposta_id}/documentos/{tipo}       Word/PDF

Nada é enviado ao InvestSUS. Tudo filtrado pelo município da sessão.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select

from config import settings
from models.municipio import Municipio
from models.proposta_ia import PropostaIA, PropostaIAVersao
from routers.auth import ip_de
from routers.investsus import DbDep, UserDep, _municipio_id
from services import investsus_federal as fed
from services import propostas_acoes as acoes_svc
from services import propostas_documentos as docs
from services import propostas_ia as ag
from services import propostas_normas as P
from services.fns_portarias_agente import IAIndisponivel
from tenancy.auditoria import registrar_auditoria

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/investsus/propostas-ia", tags=["InvestSUS — Propostas com IA"])

PERFIS_EDICAO = {"administrador_geral", "superadmin", "admin", "gestor", "financeiro", "contabilidade", "planejamento"}
PERFIS_APROVACAO = {"administrador_geral", "superadmin", "admin", "gestor"}
TEMPO_MAXIMO_GERACAO = timedelta(minutes=20)
_tarefas: set[asyncio.Task] = set()


def _pode(user, perfis: set[str], acao: str) -> None:
    if not user.administrador_geral and user.role not in perfis:
        raise HTTPException(403, f"Seu perfil não permite {acao}.")


async def _prop(db, user, proposta_id: int):
    p = await ag.carregar(db, _municipio_id(user), proposta_id)
    if p is None:
        raise HTTPException(404, "Proposta não encontrada")
    return p


def _travada(el: PropostaIA) -> bool:
    return el.estado == "gerando" and el.geracao_iniciada_em is not None and \
        datetime.utcnow() - el.geracao_iniciada_em < TEMPO_MAXIMO_GERACAO


def _dict(p, el: PropostaIA | None, d: dict | None) -> dict:
    chave = (d or {}).get("regra") or (el.regra if el else "sem_regra")
    r = P.regra(chave)
    out: dict[str, Any] = {
        "proposta": {"id": p.id, "numero": p.numero_proposta, "exercicio": p.exercicio, "objeto": p.objeto,
                     "modalidade": fed.MODALIDADES.get(ag.modalidade_de(p), {}).get("rotulo", "A classificar"),
                     "valor": ag.valor_da_proposta(p), "valor_aprovado": fed.valor_aprovado_efetivo(p),
                     "valor_aprovado_situacao": fed.situacao_valor_aprovado(p), "situacao_oficial": p.situacao_original,
                     "fase_interna": docs._fase(p),
                     "estabelecimentos": ag.estabelecimentos(p, el) if el else []},
        "regra": {"chave": chave, "nome": r["nome"], "motivo": (d or {}).get("motivo_regra"), "plano": r["plano"],
                  "campos": P.campos(r["obrigatorios"]), "permitidas": r.get("permitidas"), "cib": r.get("cib"),
                  "finalidades": [{"codigo": a, "rotulo": b, "dispositivo": c} for a, b, c in r["finalidades"]],
                  "vedacoes": [{"rotulo": v[1], **P.citar(v[2])} for v in r["vedacoes"]],
                  "documentos": [{**x, "norma": P.citar(x["dispositivo"])} for x in r["documentos"]],
                  "dispositivos": [P.citar(k) for k in r["dispositivos"]], "requer_saldo": "saldo_bloco" in r["requisitos"],
                  "requer_emergencia": bool(r["requisitos"]), "opcoes_acoes": acoes_svc.opcoes(chave), "observacao": r.get("observacao"),
                  "norma": P.N.NORMAS[r["norma"]] if r["norma"] else None, "conferido_em": P.CONFERIDO_EM},
        "elaboracao": None, "documentos": [], "aviso": ag.AVISO,
        "link_investsus": "https://investsus.saude.gov.br/",
    }
    if el:
        gerando = _travada(el)
        out["elaboracao"] = {
            "id": el.id, "estado": ("gerando" if gerando else "em_elaboracao" if el.estado == "gerando" else el.estado),
            "versao": el.versao, **ag.conteudo(el), "pendencias_ia": el.pendencias_ia or [], "validacao": el.validacao,
            "modelo_ia": el.modelo_ia, "erro_geracao": el.erro_geracao or (
                "A geração anterior foi interrompida. Tente de novo." if el.estado == "gerando" and not gerando else None),
            "atualizado_por": el.atualizado_por, "atualizado_em": ag._data(el.atualizado_em), "aprovado_por": el.aprovado_por,
            "aprovado_em": ag._data(el.aprovado_em), "nota_aprovacao": el.nota_aprovacao}
        out["documentos"] = docs.disponiveis(p, el)
    if d:
        out["diagnostico"] = ag.diagnostico_publico(d)
    return out


@router.get("/oportunidades")
async def oportunidades(db: DbDep, user: UserDep, exercicio: int = Query(None, ge=2015, le=2100)):
    return await ag.oportunidades(db, _municipio_id(user), user, exercicio or datetime.utcnow().year)


@router.get("/{proposta_id}")
async def detalhe(proposta_id: int, db: DbDep, user: UserDep, resumo: bool = False):
    """resumo=true: só o estado da geração (consulta repetida enquanto a IA trabalha)."""
    p = await _prop(db, user, proposta_id)
    el = await ag.obter(db, p.municipio_id, p, None, criar=False)
    if resumo:
        return {"estado": (el.estado if el and (el.estado != "gerando" or _travada(el)) else "em_elaboracao") if el else None,
                "erro_geracao": el.erro_geracao if el else None, "versao": el.versao if el else None}
    d = await ag.diagnosticar(db, p, user)
    return _dict(p, el, d)


async def _gerar_em_segundo_plano(municipio_id: int, proposta_id: int, user) -> None:
    from database import AsyncSessionLocal
    erro = None
    try:
        async with AsyncSessionLocal() as db:
            p = await ag.carregar(db, municipio_id, proposta_id)
            el = await ag.obter(db, municipio_id, p, user.nome)
            try:
                await ag.gerar(db, p, el, user, settings.ANTHROPIC_API_KEY)
                el.erro_geracao = None
            except IAIndisponivel as e:
                el.erro_geracao = str(e)
                if el.estado == "gerando":
                    el.estado = "em_elaboracao"
            await db.commit()
            return
    except Exception as exc:
        logger.error("Propostas IA: falha na geração da proposta %s: %s", proposta_id, exc, exc_info=True)
        erro = "Não foi possível concluir a elaboração. Tente de novo; se repetir, avise o suporte."
    async with AsyncSessionLocal() as db:
        el = (await db.execute(select(PropostaIA).where(
            PropostaIA.municipio_id == municipio_id, PropostaIA.proposta_id == proposta_id))).scalar_one_or_none()
        if el:
            el.estado, el.erro_geracao = "em_elaboracao", erro
            await db.commit()


@router.post("/{proposta_id}/gerar", status_code=202)
async def gerar(proposta_id: int, request: Request, db: DbDep, user: UserDep):
    _pode(user, PERFIS_EDICAO, "elaborar propostas")
    p = await _prop(db, user, proposta_id)
    el = await ag.obter(db, p.municipio_id, p, user.nome)
    if el.estado == "aprovada":
        raise HTTPException(409, "A proposta está aprovada. Reabra a revisão antes de elaborar de novo.")
    if _travada(el):
        raise HTTPException(409, "A elaboração desta proposta já está em andamento.")
    el.estado, el.erro_geracao, el.geracao_iniciada_em = "gerando", None, datetime.utcnow()
    await db.commit()
    await registrar_auditoria(db, "PROPOSTA_IA_GERAR", usuario=user, tabela="is_propostas_ia", registro_id=el.id,
                              detalhe=p.numero_proposta, ip=ip_de(request))
    t = asyncio.create_task(_gerar_em_segundo_plano(p.municipio_id, p.id, user))
    _tarefas.add(t)
    t.add_done_callback(_tarefas.discard)
    return {"estado": "gerando"}


class EdicaoIn(BaseModel):
    campos: dict[str, dict] | None = None       # {chave: {texto?, limite?}}
    metas: list[dict] | None = None
    plano: list[dict] | None = None
    declaracoes: dict | None = None
    documentos: dict[str, dict] | None = None
    acoes: list[dict] | None = None             # opções da aba Ações (services/propostas_acoes)
    montar_pelas_acoes: bool = False            # refaz o plano de aplicação e as metas com as ações
    confirmar: dict[str, bool] | None = None    # {código da checagem: confirmado} — só propostas_ia.CONFIRMAVEIS
    versao: int | None = Field(None, description="versão que a tela estava editando")


_DECL = {"finalidades": list, "metas_pms": list, "acoes_pas": list, "cnes_beneficiados": list, "necessidades": str, "producao": str,
         "saldo_bloco_manutencao": (int, float, type(None)), "saldo_bloco_competencia": str, "emergencia": str,
         "duplicidade_justificada": str, "capacidade_confirmada": bool}


@router.put("/{proposta_id}")
async def editar(proposta_id: int, body: EdicaoIn, request: Request, db: DbDep, user: UserDep):
    _pode(user, PERFIS_EDICAO, "editar propostas")
    p = await _prop(db, user, proposta_id)
    el = await ag.obter(db, p.municipio_id, p, user.nome)
    if _travada(el):
        raise HTTPException(409, "Aguarde: a IA está elaborando esta proposta.")
    if body.versao is not None and el.id and body.versao != el.versao:
        raise HTTPException(409, "Outra pessoa alterou esta proposta. Recarregue antes de salvar.")
    mudou = []
    if body.campos is not None:
        campos = dict(el.campos or {})
        for k, v in body.campos.items():
            if k not in P._CAMPO:
                raise HTTPException(422, f"Campo desconhecido: {k}")
            atual = dict(campos.get(k) or {})
            if "limite" in v:
                lim = v["limite"]
                if lim is not None and (not isinstance(lim, int) or not 1 <= lim <= 100_000):
                    raise HTTPException(422, "Limite de caracteres inválido.")
                atual["limite"] = lim
            if "texto" in v:
                txt = ag.sem_dado_pessoal(str(v["texto"] or ""))[:60_000]
                if txt != atual.get("texto"):
                    # avisos da IA valem para o texto dela; a pessoa que editou assume o texto
                    atual = {"limite": atual.get("limite"), "texto": txt, "origem": "pessoa", "editado_por": user.nome}
            campos[k] = atual
        el.campos = campos
        mudou.append("campos")
    if body.metas is not None:
        el.metas = [{**{k: m.get(k) for k in ("tipo", "descricao", "indicador", "forma_apuracao", "acoes", "quantidade", "unidade",
                                              "linha_base", "codigo_meta_pms", "fonte", "acao_id")},
                     "origem": "ia" if m.get("origem") == "ia" else "pessoa",
                     "avisos": m.get("avisos") if m.get("origem") == "ia" else []} for m in body.metas[:60]]
        mudou.append("metas")
    if body.plano is not None:
        linhas = []
        for x in body.plano[:200]:
            try:
                valor = round(float(x.get("valor") or 0), 2)
            except (TypeError, ValueError):
                raise HTTPException(422, "Valor inválido no plano de aplicação.")
            if valor < 0:
                raise HTTPException(422, "O plano de aplicação não aceita valor negativo.")
            linhas.append({"natureza": str(x.get("natureza") or "")[:20], "descricao": str(x.get("descricao") or "")[:300],
                           "finalidade": x.get("finalidade") or None, "valor": valor, "fonte": x.get("fonte") or "Município"})
        el.plano = linhas
        mudou.append("plano de aplicação")
    if body.declaracoes is not None:
        for k, v in body.declaracoes.items():
            if k not in _DECL or not isinstance(v, _DECL[k]):
                raise HTTPException(422, f"Informação inválida: {k}")
        el.declaracoes = {**(el.declaracoes or {}), **body.declaracoes}
        mudou.append("informações do município")
    if body.documentos is not None:
        validos = {x["codigo"] for x in P.regra(el.regra)["documentos"]}
        for k in body.documentos:
            if k not in validos:
                raise HTTPException(422, f"Documento desconhecido: {k}")
        el.documentos = {**(el.documentos or {}), **{k: {"situacao": v.get("situacao"), "referencia": str(v.get("referencia") or "")[:300],
                                                         "registrado_por": user.nome} for k, v in body.documentos.items()}}
        mudou.append("documentos")
    if body.confirmar is not None:
        conf = dict((el.declaracoes or {}).get("confirmacoes") or {})
        for k, ok in body.confirmar.items():
            if k not in ag.CONFIRMAVEIS:
                raise HTTPException(422, f"Este ponto não pode ser confirmado manualmente: {k}")
            if ok:
                conf[k] = {"por": user.nome, "em": datetime.utcnow().isoformat()}
            else:
                conf.pop(k, None)
        el.declaracoes = {**(el.declaracoes or {}), "confirmacoes": conf}
        mudou.append("confirmação de " + ", ".join(body.confirmar))
    if body.acoes is not None:
        mudou.append("ações")
    if body.montar_pelas_acoes:
        mudou.append("plano e metas montados pelas ações")
    if not mudou:
        raise HTTPException(422, "Nada para salvar.")
    d = await ag.diagnosticar(db, p, user)
    if body.acoes is not None:
        pms = d["info"]["pms"]
        try:
            itens = acoes_svc.normalizar(body.acoes, d["regra"],
                                         set(ag.cnes_disponiveis(d)) | {u.cnes for u in p.unidades if u.cnes},
                                         set(pms.get("metas") or {}), set(pms.get("acoes") or {}))
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
        for a in itens:
            a["descricao"], a["forma_descricao"] = ag.sem_dado_pessoal(a["descricao"]), ag.sem_dado_pessoal(a["forma_descricao"])
            if a["acao"].startswith("pas:"):      # guarda o nome: a PAS pode mudar depois
                a["rotulo_pas"] = pms["acoes"][a["acao"][4:]]["descricao"][:400]
        el.declaracoes = {**(el.declaracoes or {}), "acoes": itens}
    if body.montar_pelas_acoes:
        if not (el.declaracoes or {}).get("acoes"):
            raise HTTPException(422, "Marque pelo menos uma ação.")
        ag.montar_pelas_acoes(el, d)
    if el.estado == "aprovada":
        el.estado, el.aprovado_por, el.aprovado_em = "em_revisao", None, None
        mudou.append("aprovação anterior cancelada pela edição")
    elif el.estado == "em_elaboracao":
        el.estado = "em_revisao"
    el.regra = d["regra"]
    ag.aplicar_campos_de_dado(p, el, d)
    el.validacao = await ag.validar(db, p, el, d)
    await ag.registrar_versao(db, el, autor=user.nome, origem="pessoa", evento="Editado: " + ", ".join(mudou))
    await db.commit()
    await registrar_auditoria(db, "PROPOSTA_IA_EDITAR", usuario=user, tabela="is_propostas_ia", registro_id=el.id,
                              detalhe=f"{p.numero_proposta}: {', '.join(mudou)}", ip=ip_de(request))
    return _dict(p, el, d)


@router.post("/{proposta_id}/validar")
async def validar(proposta_id: int, db: DbDep, user: UserDep):
    _pode(user, PERFIS_EDICAO, "validar propostas")
    p = await _prop(db, user, proposta_id)
    el = await ag.obter(db, p.municipio_id, p, user.nome)
    d = await ag.diagnosticar(db, p, user)
    el.regra = d["regra"]
    if el.estado != "aprovada":
        ag.aplicar_campos_de_dado(p, el, d)
    el.validacao = await ag.validar(db, p, el, d)
    await db.commit()
    return _dict(p, el, d)


class AprovacaoIn(BaseModel):
    nota: str | None = Field(None, max_length=2000)
    confirmo_revisao: bool = False
    versao: int


@router.post("/{proposta_id}/aprovar")
async def aprovar(proposta_id: int, body: AprovacaoIn, request: Request, db: DbDep, user: UserDep):
    _pode(user, PERFIS_APROVACAO, "aprovar propostas")
    p = await _prop(db, user, proposta_id)
    el = await ag.obter(db, p.municipio_id, p, user.nome, criar=False)
    if el is None:
        raise HTTPException(404, "Proposta ainda não elaborada.")
    if body.versao != el.versao:
        raise HTTPException(409, "A proposta mudou desde que você abriu a tela. Recarregue e revise de novo.")
    if _travada(el):
        raise HTTPException(409, "Aguarde: a IA está elaborando esta proposta.")
    if not body.confirmo_revisao:
        raise HTTPException(422, "Confirme que revisou o conteúdo.")
    d = await ag.diagnosticar(db, p, user)
    el.validacao = await ag.validar(db, p, el, d)
    if el.validacao["resultado"] != ag.APTO:
        await db.commit()
        raise HTTPException(409, f"A validação está como “{el.validacao['resultado']}”. Resolva os pontos antes de aprovar.")
    el.estado, el.aprovado_por, el.aprovado_em, el.nota_aprovacao = "aprovada", user.nome, datetime.utcnow(), body.nota
    await ag.registrar_versao(db, el, autor=user.nome, origem="pessoa", evento="Aprovada na revisão humana")
    await db.commit()
    await registrar_auditoria(db, "PROPOSTA_IA_APROVAR", usuario=user, tabela="is_propostas_ia", registro_id=el.id,
                              detalhe=p.numero_proposta, ip=ip_de(request))
    return _dict(p, el, d)


@router.post("/{proposta_id}/reabrir")
async def reabrir(proposta_id: int, request: Request, db: DbDep, user: UserDep):
    _pode(user, PERFIS_APROVACAO, "reabrir propostas")
    p = await _prop(db, user, proposta_id)
    el = await ag.obter(db, p.municipio_id, p, user.nome, criar=False)
    if el is None or el.estado != "aprovada":
        raise HTTPException(409, "Só proposta aprovada pode ser reaberta.")
    el.estado, el.aprovado_por, el.aprovado_em = "em_revisao", None, None
    await ag.registrar_versao(db, el, autor=user.nome, origem="pessoa", evento="Revisão reaberta")
    await db.commit()
    await registrar_auditoria(db, "PROPOSTA_IA_REABRIR", usuario=user, tabela="is_propostas_ia", registro_id=el.id,
                              detalhe=p.numero_proposta, ip=ip_de(request))
    return {"ok": True}


class DiligenciaIn(BaseModel):
    parecer_id: int | None = None
    teor: str = Field("", max_length=30_000)


@router.post("/{proposta_id}/diligencia")
async def diligencia(proposta_id: int, body: DiligenciaIn, request: Request, db: DbDep, user: UserDep):
    _pode(user, PERFIS_EDICAO, "responder diligências")
    p = await _prop(db, user, proposta_id)
    el = await ag.obter(db, p.municipio_id, p, user.nome)
    if _travada(el):
        raise HTTPException(409, "Aguarde: a IA está elaborando esta proposta.")
    parecer = None
    if body.parecer_id is not None:
        pa = next((x for x in p.pareceres if x.id == body.parecer_id), None)
        if pa is None:
            raise HTTPException(404, "Parecer não encontrado nesta proposta.")
        parecer = {"id": pa.id, "area": pa.area_responsavel, "data": ag._data(pa.data_parecer), "texto": pa.texto,
                   "prazo_resposta": ag._data(pa.prazo_resposta)}
    if not (body.teor.strip() or (parecer and parecer["texto"])):
        raise HTTPException(422, "Informe o teor da diligência.")
    try:
        item = await ag.analisar_diligencia(db, p, el, user, body.teor, parecer, settings.ANTHROPIC_API_KEY)
    except IAIndisponivel as e:
        raise HTTPException(503, str(e)) from e
    await db.commit()
    await registrar_auditoria(db, "PROPOSTA_IA_DILIGENCIA", usuario=user, tabela="is_propostas_ia", registro_id=el.id,
                              detalhe=p.numero_proposta, ip=ip_de(request))
    return item


@router.get("/{proposta_id}/versoes")
async def versoes(proposta_id: int, db: DbDep, user: UserDep):
    p = await _prop(db, user, proposta_id)
    el = await ag.obter(db, p.municipio_id, p, None, criar=False)
    if el is None:
        return []
    return [{"versao": v.versao, "autor": v.autor, "origem": v.origem, "evento": v.evento, "criado_em": ag._data(v.criado_em),
             "fontes": v.fontes or []}
            for v in (await db.execute(select(PropostaIAVersao).where(
                PropostaIAVersao.elaboracao_id == el.id, PropostaIAVersao.municipio_id == p.municipio_id)
                .order_by(PropostaIAVersao.versao.desc()))).scalars()]


@router.get("/{proposta_id}/versoes/{versao}")
async def versao(proposta_id: int, versao: int, db: DbDep, user: UserDep):
    p = await _prop(db, user, proposta_id)
    el = await ag.obter(db, p.municipio_id, p, None, criar=False)
    v = el and (await db.execute(select(PropostaIAVersao).where(
        PropostaIAVersao.elaboracao_id == el.id, PropostaIAVersao.municipio_id == p.municipio_id,
        PropostaIAVersao.versao == versao))).scalar_one_or_none()
    if not v:
        raise HTTPException(404, "Versão não encontrada")
    return {"versao": v.versao, "autor": v.autor, "origem": v.origem, "evento": v.evento, "criado_em": ag._data(v.criado_em),
            "conteudo": v.conteudo, "fontes": v.fontes or []}


@router.get("/{proposta_id}/documentos/{tipo}")
async def documento(proposta_id: int, tipo: str, request: Request, db: DbDep, user: UserDep,
                    formato: str = Query("docx", pattern="^(docx|pdf)$")):
    p = await _prop(db, user, proposta_id)
    el = await ag.obter(db, p.municipio_id, p, None, criar=False)
    if el is None:
        raise HTTPException(404, "Proposta ainda não elaborada.")
    info = next((x for x in docs.disponiveis(p, el) if x["codigo"] == tipo), None)
    if info is None:
        raise HTTPException(404, "Documento desconhecido")
    if not info["disponivel"]:
        raise HTTPException(409, info["motivo"])
    mun = (await db.execute(select(Municipio).where(Municipio.id == p.municipio_id))).scalar_one()
    conteudo, mime, nome = docs.gerar(tipo, formato, p, el, mun)
    await registrar_auditoria(db, "PROPOSTA_IA_DOCUMENTO", usuario=user, tabela="is_propostas_ia", registro_id=el.id,
                              detalhe=nome, ip=ip_de(request))
    return Response(conteudo, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{nome}"'})
