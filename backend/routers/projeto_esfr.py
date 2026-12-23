"""
/api/projeto-esfr — projeto da equipe de Saúde da Família Ribeirinha, com mapa da área coberta (área restrita).

Sempre o município da sessão. Consulta: qualquer perfil do município. Alteração: admin, gestor, planejamento e coordenação da APS.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from database import get_db
from models.municipio import Municipio
from models.projeto_esfr import ProjetoEsfr, ProjetoEsfrFoto
from routers.auth import ip_de
from services import projeto_esfr as E
from services import projeto_esfr_documento as documento
from services import projeto_esfr_geo as geo
from services import projeto_esfr_normas as normas
from services import radar_aps as radar
from services import radar_aps_saida as saida
from services.radar_aps_documentos import _nome_municipio
from tenancy.auditoria import registrar_auditoria
from tenancy.escopo import SessaoMunicipal, garantir_do_municipio

router = APIRouter(prefix="/api/projeto-esfr", tags=["Projeto eSFR"])

PERFIS_EDICAO = {"admin", "gestor", "planejamento", "coordenador"}
MAX_FOTO = 12 * 1024 * 1024
MAX_FOTOS = 30


def _pode_editar(u) -> None:
    if not (u.administrador_geral or u.role in PERFIS_EDICAO):
        raise HTTPException(403, "Seu perfil só pode consultar o projeto")


class CriarIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    titulo: str = Field(min_length=3, max_length=200)
    dados: E.Dados = E.Dados()


class SalvarIn(CriarIn):
    versao: int


async def _projeto(db: AsyncSession, current, pid: int) -> ProjetoEsfr:
    p = await garantir_do_municipio(db, current, await db.get(ProjetoEsfr, pid), "projeto_esfr", pid)
    if p.excluido_em:
        raise HTTPException(404, "Projeto não encontrado")
    return p


async def _contorno(db: AsyncSession, current) -> tuple[Municipio, list | None]:
    m = await db.get(Municipio, current.municipio_id)
    return m, geo.contorno_municipal(await radar.malha(db, m.uf), current.municipio_ibge)


async def _detalhe(db: AsyncSession, current, p: ProjetoEsfr) -> dict:
    d = E.Dados.model_validate(p.dados)
    params = await E.parametros(db, current.municipio_id)
    m, contorno = await _contorno(db, current)
    prof, logistica = E.limites(params, normas.territorio(d.equipe.territorio, m.uf))
    fotos = (await db.execute(select(ProjetoEsfrFoto.id, ProjetoEsfrFoto.alvo, ProjetoEsfrFoto.legenda)
                              .where(ProjetoEsfrFoto.projeto_id == p.id).order_by(ProjetoEsfrFoto.id))).all()
    return {"id": p.id, "titulo": p.titulo, "versao": p.versao, "atualizado_em": p.atualizado_em, "atualizado_por": p.atualizado_por,
            "pode_editar": bool(current.administrador_geral or current.role in PERFIS_EDICAO),
            "dados": d.model_dump(), "fotos": [{"id": a, "alvo": b, "legenda": c} for a, b, c in fotos],
            "soma": E.soma(d), "cobertura": geo.cobertura(d), "contorno": contorno, "limites": prof | logistica,
            "estimativa": E.estimativa(d, params, m.uf), "nome_documento": documento.titulo(d),
            "conferencia": E.conferir(d, params, await E.equipes_cnes(db, current.municipio_id), contorno, [f.alvo for f in fotos], m.uf),
            "normas": {"conferido_em": normas.CONFERIDO_EM, "matriz": normas.MATRIZ, "passos": normas.passos(d.equipe.solicitacao),
                       "folha": normas.folha(d, m.uf)}}


@router.get("")
async def listar(current: SessaoMunicipal, db: AsyncSession = Depends(get_db)):
    ps = (await db.execute(select(ProjetoEsfr).where(ProjetoEsfr.municipio_id == current.municipio_id, ProjetoEsfr.excluido_em.is_(None))
                           .order_by(ProjetoEsfr.atualizado_em.desc()))).scalars()
    return {"pode_editar": bool(current.administrador_geral or current.role in PERFIS_EDICAO),
            "projetos": [{"id": p.id, "titulo": p.titulo, "atualizado_em": p.atualizado_em, "atualizado_por": p.atualizado_por,
                          **E.soma(E.Dados.model_validate(p.dados))} for p in ps]}


@router.post("", status_code=201)
async def criar(body: CriarIn, request: Request, current: SessaoMunicipal, db: AsyncSession = Depends(get_db)):
    _pode_editar(current)
    p = ProjetoEsfr(municipio_id=current.municipio_id, titulo=body.titulo, dados=body.dados.model_dump(mode="json"),
                    criado_por=current.username, atualizado_por=current.username)
    db.add(p)
    await db.commit()
    await registrar_auditoria(db, "PROJETO_ESFR_CRIADO", usuario=current, ip=ip_de(request), tabela="projeto_esfr", registro_id=p.id)
    return {"id": p.id}


@router.post("/importar-mapa")
async def importar_mapa(current: SessaoMunicipal, arquivo: UploadFile = File(...)):
    """Lê o arquivo e devolve pontos, percursos e áreas para o usuário associar às comunidades. Nada é gravado aqui."""
    _pode_editar(current)
    conteudo = await arquivo.read(geo.MAX_ARQUIVO + 1)
    try:
        return await run_in_threadpool(geo.ler_arquivo, conteudo)
    except geo.ArquivoInvalido as e:
        raise HTTPException(422, str(e)) from e


class LinkIn(BaseModel):
    link: str = Field(min_length=10, max_length=300)


@router.post("/abrir-link")
async def abrir_link(body: LinkIn, current: SessaoMunicipal):
    """Endereço completo de um link curto do Google Maps, para a tela ler a posição. Nada é gravado aqui."""
    _pode_editar(current)
    try:
        return {"link": await geo.abrir_link_curto(body.link)}
    except geo.ArquivoInvalido as e:
        raise HTTPException(422, str(e)) from e


@router.get("/{pid}")
async def abrir(pid: int, current: SessaoMunicipal, db: AsyncSession = Depends(get_db)):
    return await _detalhe(db, current, await _projeto(db, current, pid))


@router.put("/{pid}")
async def salvar(pid: int, body: SalvarIn, request: Request, current: SessaoMunicipal, db: AsyncSession = Depends(get_db)):
    _pode_editar(current)
    p = await _projeto(db, current, pid)
    r = await db.execute(update(ProjetoEsfr).where(ProjetoEsfr.id == p.id, ProjetoEsfr.versao == body.versao).values(
        titulo=body.titulo, dados=body.dados.model_dump(mode="json"), versao=body.versao + 1,
        atualizado_por=current.username, atualizado_em=datetime.utcnow()).execution_options(synchronize_session=False))
    if not r.rowcount:
        await db.rollback()
        raise HTTPException(409, "Outra pessoa salvou este projeto depois que você abriu. Reabra para ver a versão atual.")
    await db.commit()
    await db.refresh(p)
    await registrar_auditoria(db, "PROJETO_ESFR_SALVO", usuario=current, ip=ip_de(request), tabela="projeto_esfr", registro_id=pid,
                              detalhe=f"versão {p.versao}")
    return await _detalhe(db, current, p)


@router.delete("/{pid}")
async def excluir(pid: int, request: Request, current: SessaoMunicipal, db: AsyncSession = Depends(get_db)):
    _pode_editar(current)
    p = await _projeto(db, current, pid)
    p.excluido_em, p.atualizado_por = datetime.utcnow(), current.username
    await db.commit()
    await registrar_auditoria(db, "PROJETO_ESFR_EXCLUIDO", usuario=current, ip=ip_de(request), tabela="projeto_esfr", registro_id=pid)
    return {"ok": True}


# ── Fotos ─────────────────────────────────────────────────────────────────

@router.post("/{pid}/fotos", status_code=201)
async def enviar_foto(pid: int, request: Request, current: SessaoMunicipal, alvo: str = Form(pattern=r"^[a-z0-9]{1,16}$"),
                      legenda: str = Form(min_length=3, max_length=300), arquivo: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    _pode_editar(current)
    p = await _projeto(db, current, pid)
    conteudo = await arquivo.read(MAX_FOTO + 1)
    if len(conteudo) > MAX_FOTO:
        raise HTTPException(413, "A foto passa de 12 MB")
    if (await db.scalar(select(func.count()).select_from(ProjetoEsfrFoto).where(ProjetoEsfrFoto.projeto_id == p.id))) >= MAX_FOTOS:
        raise HTTPException(422, f"O projeto já tem {MAX_FOTOS} fotos")
    try:
        img = await run_in_threadpool(geo.foto_jpeg, conteudo)
    except geo.ArquivoInvalido as e:
        raise HTTPException(422, str(e)) from e
    f = ProjetoEsfrFoto(municipio_id=current.municipio_id, projeto_id=p.id, alvo=alvo, legenda=legenda.strip(), imagem=img, enviado_por=current.username)
    db.add(f)
    await db.commit()
    await registrar_auditoria(db, "PROJETO_ESFR_FOTO", usuario=current, ip=ip_de(request), tabela="projeto_esfr_foto", registro_id=f.id)
    return {"id": f.id}


async def _foto(db: AsyncSession, current, pid: int, fid: int) -> ProjetoEsfrFoto:
    await _projeto(db, current, pid)
    f = await garantir_do_municipio(db, current, await db.get(ProjetoEsfrFoto, fid), "projeto_esfr_foto", fid)
    if f.projeto_id != pid:
        raise HTTPException(404, "Foto não encontrada")
    return f


@router.get("/{pid}/fotos/{fid}")
async def ver_foto(pid: int, fid: int, current: SessaoMunicipal, db: AsyncSession = Depends(get_db)):
    return Response((await _foto(db, current, pid, fid)).imagem, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


@router.delete("/{pid}/fotos/{fid}")
async def excluir_foto(pid: int, fid: int, request: Request, current: SessaoMunicipal, db: AsyncSession = Depends(get_db)):
    _pode_editar(current)
    await db.delete(await _foto(db, current, pid, fid))
    await db.commit()
    await registrar_auditoria(db, "PROJETO_ESFR_FOTO_EXCLUIDA", usuario=current, ip=ip_de(request), tabela="projeto_esfr_foto", registro_id=fid)
    return {"ok": True}


# ── Arquivos gerados ──────────────────────────────────────────────────────

class GerarIn(BaseModel):
    formato: Literal["docx", "pdf", "png"]     # png = só o mapa


@router.post("/{pid}/documento")
async def gerar(pid: int, body: GerarIn, request: Request, current: SessaoMunicipal, db: AsyncSession = Depends(get_db)):
    p = await _projeto(db, current, pid)
    d = E.Dados.model_validate(p.dados)
    m, contorno = await _contorno(db, current)
    nome = _nome_municipio(m.nome)
    mapa = await geo.mapa_png(d, contorno, f"{nome}/{m.uf}")
    if body.formato == "png":
        if not mapa:
            raise HTTPException(422, "Marque ao menos um ponto no mapa")
        conteudo, mime = mapa, "image/png"
    else:
        fotos = [(f.alvo, f.imagem, f.legenda) for f in (await db.execute(
            select(ProjetoEsfrFoto).where(ProjetoEsfrFoto.projeto_id == p.id).order_by(ProjetoEsfrFoto.id))).scalars()]
        doc = documento.montar(d, nome, m.uf, await E.parametros(db, current.municipio_id), mapa, fotos)
        conteudo, mime = await run_in_threadpool(saida.gerar, doc, body.formato), saida.MIME[body.formato]
    await registrar_auditoria(db, "PROJETO_ESFR_DOCUMENTO", usuario=current, ip=ip_de(request), tabela="projeto_esfr", registro_id=pid, detalhe=body.formato)
    arq = f"{'mapa' if body.formato == 'png' else 'projeto'}-esfr-{pid}-{date.today():%Y-%m-%d}.{body.formato}"
    return Response(conteudo, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{arq}"'})
