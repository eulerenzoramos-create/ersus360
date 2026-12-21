"""
Router: Radar APS — comparação entre municípios com dados públicos e agregados.

  GET  /api/radar-aps/ranking            ranking da UF por quadrimestre e recorte
  GET  /api/radar-aps/estados            comparação entre os estados coletados
  GET  /api/radar-aps/nacional           municípios de todos os estados coletados, em páginas
  GET  /api/radar-aps/municipio/{mun}    histórico e indicadores de um município
  GET  /api/radar-aps/malha              contorno dos municípios da UF (IBGE)
  GET  /api/radar-aps/metodologia        como o índice é calculado
  GET  /api/radar-aps/painel             painel do município da sessão (área restrita)
  GET  /api/radar-aps/equipe/{ine}       ficha da equipe do município da sessão (área restrita)
  GET  /api/radar-aps/vinculo            cálculo do vínculo por equipe, cenários e causas (área restrita)
  GET  /api/radar-aps/vinculo/{ine}/simular   simulação livre, nada é gravado (área restrita)
  GET  /api/radar-aps/bucal              produção, dentistas e registros da saúde bucal (área restrita)
  GET  /api/radar-aps/auditoria          alertas automáticos do município (área restrita)
  GET  /api/radar-aps/conferencia        confronto entre as fontes oficiais do município (área restrita)
  GET  /api/radar-aps/financeiro         pago, previsto, máximo e recursos em risco (área restrita)
  GET  /api/radar-aps/plano              ações do município; /plano/sugestoes traz as sugeridas pela auditoria (área restrita)
  POST /api/radar-aps/plano              cria ações; PUT e DELETE /plano/{id} e POST /plano/{id}/acompanhamento (perfil de edição)
  GET  /api/radar-aps/capacitacao        temas de capacitação das ações em aberto, para a Academia (área restrita)
  GET  /api/radar-aps/documentos         documentos disponíveis; POST gera em Word, PDF ou Excel (área restrita)
  POST /api/radar-aps/sincronizar        consulta as fontes públicas agora

Exige login e município na sessão (a área pública é outro router: radar_aps_publico). Ranking, município e malha trazem outros municípios de propósito: é dado público do SIAPS
e do IBGE (mesmo padrão `mun` do comparativo da Vigilância). Eles leem só as tabelas
radar_aps_*. As rotas de área restrita leem dados internos e usam sempre o município da sessão.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from routers.auth import ip_de
from routers.fns_previsao import _pode_editar
from services import radar_aps as radar
from services import radar_aps_auditoria as auditoria_aps
from services import radar_aps_bucal as bucal_aps
from services import radar_aps_coleta as coleta
from services import radar_aps_conferencia as conferencia_aps
from services import radar_aps_documentos as documentos_aps
from services import radar_aps_financeiro as financeiro_aps
from services import radar_aps_nacional as nacional
from services import radar_aps_painel as interno
from services import radar_aps_plano as plano_aps
from services import radar_aps_raiox as raiox_aps
from services import radar_aps_saida as saida_aps
from services import radar_aps_vinculo as vinculo_aps
from tenancy.auditoria import registrar_auditoria
from tenancy.escopo import SessaoMunicipal, garantir_do_municipio

router = APIRouter(prefix="/api/radar-aps", tags=["Radar APS"])


def _uf_do_radar(current: SessaoMunicipal, uf: Optional[str] = Query(None, pattern="^[A-Z]{2}$")) -> str:
    """Sem escolha, o estado do município da sessão; se ele ainda não foi habilitado, o primeiro do Radar."""
    ufs = coleta.ufs_habilitadas() or ["AM"]
    return uf or (current.municipio_uf if current.municipio_uf in ufs else ufs[0])


UF = Depends(_uf_do_radar)


@router.get("/ranking")
async def ranking(
    current: SessaoMunicipal, uf: str = UF,
    quadrimestre: Optional[str] = Query(None, pattern=r"^\d{4}Q[1-3]$"),
    recorte: Literal["geral", "vinculo", "qualidade", "bucal", "emulti"] = "geral",
    porte: Optional[Literal["ate20", "ate50", "ate100", "acima100"]] = None,
    regiao: Optional[str] = Query(None, max_length=120), regiao_saude: Optional[str] = Query(None, pattern=r"^\d{1,10}$"),
    macro: Optional[str] = Query(None, pattern=r"^\d{1,10}$"), municipio: Optional[str] = Query(None, pattern=r"^\d{7}$"),
    db: AsyncSession = Depends(get_db)):
    """`municipio` = o município escolhido na tela para destacar (nenhum por padrão)."""
    return await radar.ranking(db, uf, municipio or "", quadrimestre, recorte, porte, regiao,
                               regiao_saude, macro)


@router.get("/analise")
async def analise(current: SessaoMunicipal, uf: str = UF,
                  quadrimestre: Optional[str] = Query(None, pattern=r"^\d{4}Q[1-3]$"), municipio: Optional[str] = Query(None, pattern=r"^\d{7}$"),
                  db: AsyncSession = Depends(get_db)):
    """Todos os municípios do estado, só com dado público agregado do SIAPS."""
    return await raiox_aps.estado(db, uf, municipio or "", quadrimestre)


@router.get("/raiox/{mun}")
async def raiox(current: SessaoMunicipal, mun: str = Path(pattern=r"^\d{7}$"),
                quadrimestre: Optional[str] = Query(None, pattern=r"^\d{4}Q[1-3]$"), db: AsyncSession = Depends(get_db)):
    """Raio-x de qualquer município já coletado (de qualquer estado habilitado): só dado público agregado."""
    r = await raiox_aps.raiox(db, mun, quadrimestre)
    if r is None:
        raise HTTPException(404, "Município ainda não coletado pelo Radar APS")
    return r


@router.get("/estados")
async def estados(
    current: SessaoMunicipal, quadrimestre: Optional[str] = Query(None, pattern=r"^\d{4}Q[1-3]$"),
    recorte: Literal["geral", "vinculo", "qualidade", "bucal", "emulti"] = "geral",
    uf_destaque: Optional[str] = Query(None, pattern="^[A-Z]{2}$"), db: AsyncSession = Depends(get_db)):
    return await nacional.estados(db, uf_destaque or "", quadrimestre, recorte)


@router.get("/nacional")
async def nacional_municipios(
    current: SessaoMunicipal, quadrimestre: Optional[str] = Query(None, pattern=r"^\d{4}Q[1-3]$"),
    recorte: Literal["geral", "vinculo", "qualidade", "bucal", "emulti"] = "geral",
    porte: Optional[Literal["ate20", "ate50", "ate100", "acima100"]] = None,
    regiao_pais: Optional[Literal["Norte", "Nordeste", "Centro-Oeste", "Sudeste", "Sul"]] = None,
    busca: Optional[str] = Query(None, max_length=60), pagina: int = Query(1, ge=1, le=200),
    municipio: Optional[str] = Query(None, pattern=r"^\d{7}$"), db: AsyncSession = Depends(get_db)):
    return await nacional.municipios(db, municipio or "", quadrimestre, recorte, porte, regiao_pais, busca, pagina)


@router.get("/municipio/{mun}")
async def municipio(current: SessaoMunicipal, mun: str = Path(pattern=r"^\d{7}$"), db: AsyncSession = Depends(get_db)):
    r = await radar.municipio(db, mun)
    if r is None:
        raise HTTPException(404, "Município ainda não coletado pelo Radar APS")
    return r


@router.get("/malha")
async def malha(current: SessaoMunicipal, uf: str = UF, db: AsyncSession = Depends(get_db)):
    g = await radar.malha(db, uf)
    if g is None:
        raise HTTPException(404, "Mapa ainda não coletado para esta UF")
    return g


@router.get("/metodologia")
async def metodologia(current: SessaoMunicipal):
    return radar.metodologia()


@router.get("/painel")
async def painel(current: SessaoMunicipal, quadrimestre: Optional[str] = Query(None, pattern=r"^\d{4}Q[1-3]$"),
                 db: AsyncSession = Depends(get_db)):
    return await interno.municipal(db, current.municipio_id, current.municipio_ibge, quadrimestre)


@router.get("/equipe/{ine}")
async def equipe(current: SessaoMunicipal, ine: str = Path(pattern=r"^\d{10}$"), db: AsyncSession = Depends(get_db)):
    r = await interno.equipe(db, current.municipio_id, ine)
    if r is None:
        raise HTTPException(404, "Equipe não encontrada neste município")
    return r


@router.get("/vinculo")
async def vinculo(current: SessaoMunicipal, competencia: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}$"),
                  db: AsyncSession = Depends(get_db)):
    return await vinculo_aps.painel(db, current.municipio_id, current.municipio_ibge, competencia)


Mais = Annotated[int, Query(ge=0, le=10000)]


@router.get("/vinculo/{ine}/simular")
async def simular_vinculo(
    current: SessaoMunicipal, ine: str = Path(pattern=r"^\d{10}$"), competencia: str = Query(pattern=r"^\d{4}-\d{2}$"),
    cadastro_completo: Mais = 0, sem_criterio: Mais = 0, idoso_crianca: Mais = 0, bpc_pbf: Mais = 0,
    ambos: Mais = 0, satisfacao: Optional[Literal["nenhuma", "abaixo5", "acima5"]] = None,
    parametro: Optional[int] = Query(None, ge=500, le=5000), db: AsyncSession = Depends(get_db)):
    try:
        r = await vinculo_aps.simular(db, current.municipio_id, ine, competencia, {
            "B": cadastro_completo, "D": sem_criterio, "E": idoso_crianca, "F": bpc_pbf, "G": ambos}, satisfacao, parametro)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    if r is None:
        raise HTTPException(404, "Equipe sem relatório de vínculo nesta competência")
    return r


MES = r"^20\d{2}-(0[1-9]|1[0-2])$"


@router.get("/bucal")
async def bucal(current: SessaoMunicipal, treinamento: Optional[str] = Query(None, pattern=MES), db: AsyncSession = Depends(get_db)):
    return await bucal_aps.painel(db, current.municipio_id, current.municipio_ibge, treinamento)


@router.get("/auditoria")
async def auditoria(current: SessaoMunicipal, db: AsyncSession = Depends(get_db)):
    return await auditoria_aps.painel(db, current.municipio_id, current.municipio_ibge)


@router.get("/conferencia")
async def conferencia(current: SessaoMunicipal, db: AsyncSession = Depends(get_db)):
    return await conferencia_aps.painel(db, current.municipio_id, current.municipio_ibge)


@router.get("/financeiro")
async def financeiro(current: SessaoMunicipal, parcela: Optional[str] = Query(None, pattern=r"^20\d{4}$"), db: AsyncSession = Depends(get_db)):
    return await financeiro_aps.painel(db, current.municipio_id, parcela)


# ── Plano de ação ─────────────────────────────────────────────────────────────

Curto = Annotated[Optional[str], Field(max_length=200)]
Longo = Annotated[Optional[str], Field(max_length=4000)]
Situacao = Literal["nao_iniciada", "em_andamento", "concluida", "cancelada"]


class AcaoCampos(BaseModel):
    """Campos que o gestor edita. A situação muda só pelo acompanhamento, para o histórico nunca faltar."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    categoria: Curto = None
    evidencia: Longo = None
    causa: Longo = None
    acao: Optional[str] = Field(None, min_length=3, max_length=4000)
    responsavel: Curto = None
    prazo: Optional[date] = None
    meta: Longo = None
    resultado_esperado: Longo = None
    prioridade: Optional[Literal["alta", "media", "baixa"]] = None
    ritmo: Optional[Literal["semanal", "mensal", "quadrimestral"]] = None
    capacitacao: Curto = None


class AcaoNova(AcaoCampos):
    chave: Optional[str] = Field(None, max_length=120)
    ine: Optional[str] = Field(None, pattern=r"^\d{10}$")
    equipe: Curto = None
    tipo: Optional[str] = Field(None, max_length=20)
    unidade: Curto = None
    indicador: Curto = None
    problema: str = Field(min_length=3, max_length=300)
    fonte: Optional[str] = Field(None, max_length=300)
    acao: str = Field(min_length=3, max_length=4000)


class AcoesIn(BaseModel):
    acoes: list[AcaoNova] = Field(min_length=1, max_length=100)


class AcompanhamentoIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    status: Situacao
    texto: str = Field(min_length=3, max_length=2000)
    evidencia_conclusao: Longo = None


@router.get("/plano")
async def plano(current: SessaoMunicipal, db: AsyncSession = Depends(get_db)):
    return await plano_aps.painel(db, current.municipio_id)


@router.get("/plano/sugestoes")
async def plano_sugestoes(current: SessaoMunicipal, db: AsyncSession = Depends(get_db)):
    return {"sugestoes": await plano_aps.sugestoes(db, current.municipio_id, current.municipio_ibge)}


@router.post("/plano", status_code=201)
async def plano_criar(body: AcoesIn, request: Request, current: SessaoMunicipal, db: AsyncSession = Depends(get_db)):
    _pode_editar(current)
    if any(a.capacitacao and a.capacitacao not in plano_aps.TEMAS for a in body.acoes):
        raise HTTPException(422, "Tema de capacitação desconhecido")
    ids, repetidas = await plano_aps.criar(db, current.municipio_id, [a.model_dump() for a in body.acoes], current.username)
    await registrar_auditoria(db, "RADAR_APS_ACAO_CRIADA", usuario=current, ip=ip_de(request), tabela="radar_aps_acao",
                              registro_id=ids[0] if len(ids) == 1 else None, detalhe=f"{len(ids)} criadas, {repetidas} já estavam no plano")
    return {"criadas": len(ids), "ja_no_plano": repetidas}


async def _acao(db: AsyncSession, current, acao_id: int):
    a = await garantir_do_municipio(db, current, await db.get(plano_aps.RadarApsAcao, acao_id), "radar_aps_acao", acao_id)
    if a.excluido_em:
        raise HTTPException(404, "Registro não encontrado")
    return a


@router.put("/plano/{acao_id}")
async def plano_editar(acao_id: int, body: AcaoCampos, request: Request, current: SessaoMunicipal, db: AsyncSession = Depends(get_db)):
    _pode_editar(current)
    a = await _acao(db, current, acao_id)
    mud = body.model_dump(exclude_unset=True)
    if any(k in mud and not mud[k] for k in ("acao", "prioridade", "ritmo")):
        raise HTTPException(422, "Ação, prioridade e ritmo não podem ficar vazios")
    if mud.get("capacitacao") and mud["capacitacao"] not in plano_aps.TEMAS:
        raise HTTPException(422, "Tema de capacitação desconhecido")
    for k, v in mud.items():
        setattr(a, k, v)
    a.atualizado_por, a.atualizado_em = current.username, datetime.utcnow()
    await db.commit()
    await registrar_auditoria(db, "RADAR_APS_ACAO_EDITADA", usuario=current, ip=ip_de(request), tabela="radar_aps_acao", registro_id=acao_id,
                              detalhe=", ".join(sorted(mud)))
    return {"ok": True}


@router.post("/plano/{acao_id}/acompanhamento", status_code=201)
async def plano_acompanhar(acao_id: int, body: AcompanhamentoIn, request: Request, current: SessaoMunicipal, db: AsyncSession = Depends(get_db)):
    _pode_editar(current)
    a = await _acao(db, current, acao_id)
    try:
        db.add(plano_aps.acompanhar(a, body.status, body.texto, current.username, body.evidencia_conclusao))
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    await db.commit()
    await registrar_auditoria(db, "RADAR_APS_ACAO_ACOMPANHADA", usuario=current, ip=ip_de(request), tabela="radar_aps_acao", registro_id=acao_id,
                              detalhe=body.status)
    return {"ok": True}


@router.delete("/plano/{acao_id}")
async def plano_excluir(acao_id: int, request: Request, current: SessaoMunicipal, db: AsyncSession = Depends(get_db)):
    _pode_editar(current)
    a = await _acao(db, current, acao_id)
    a.excluido_em, a.atualizado_por = datetime.utcnow(), current.username
    await db.commit()
    await registrar_auditoria(db, "RADAR_APS_ACAO_EXCLUIDA", usuario=current, ip=ip_de(request), tabela="radar_aps_acao", registro_id=acao_id)
    return {"ok": True}


@router.get("/capacitacao")
async def capacitacao(current: SessaoMunicipal, db: AsyncSession = Depends(get_db)):
    return await plano_aps.capacitacao(db, current.municipio_id)


# ── Documentos ────────────────────────────────────────────────────────────────

class DocumentoIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    tipo: Literal[tuple(documentos_aps.TIPOS)]
    formato: Literal["docx", "pdf", "xlsx"]
    ine: Optional[str] = Field(None, pattern=r"^\d{10}$")
    numero: Optional[str] = Field(None, max_length=60)
    assinante: Optional[str] = Field(None, max_length=150)
    cargo: Optional[str] = Field(None, max_length=150)
    assunto: Optional[str] = Field(None, max_length=300)
    texto: Optional[str] = Field(None, max_length=12000)

    @model_validator(mode="after")
    def _equipe_escolhida(self):
        if self.tipo == "equipe" and not self.ine:
            raise ValueError("Escolha a equipe")
        return self


@router.get("/documentos")
async def documentos(current: SessaoMunicipal):
    return {"tipos": [{"id": k, "nome": n, "descricao": d, "oficio": k in documentos_aps.OFICIOS} for k, (n, d) in documentos_aps.TIPOS.items()]}


@router.post("/documentos")
async def gerar_documento(body: DocumentoIn, request: Request, current: SessaoMunicipal, db: AsyncSession = Depends(get_db)):
    d = await documentos_aps.montar(db, current.municipio_id, current.municipio_ibge, body.tipo, body.model_dump())
    if d is None:
        raise HTTPException(404, "Equipe não encontrada neste município")
    conteudo = saida_aps.gerar(d, body.formato)
    await registrar_auditoria(db, "RADAR_APS_DOCUMENTO", usuario=current, ip=ip_de(request), detalhe=f"{body.tipo} em {body.formato}"
                              + (f", equipe {body.ine}" if body.ine else ""))
    nome = f"radar-aps-{body.tipo.replace('_', '-')}-{date.today():%Y-%m-%d}.{body.formato}"
    return Response(conteudo, media_type=saida_aps.MIME[body.formato], headers={"Content-Disposition": f'attachment; filename="{nome}"'})


@router.post("/sincronizar")
async def sincronizar(request: Request, current: SessaoMunicipal, uf: str = UF, db: AsyncSession = Depends(get_db)):
    _pode_editar(current)
    if uf not in coleta.ufs_habilitadas():
        raise HTTPException(422, "UF ainda não habilitada no Radar APS")
    try:
        r = await coleta.sincronizar_uf(db, uf)
    except coleta.ColetaRecente as e:
        raise HTTPException(429, str(e))
    except coleta.ColetaIndisponivel as e:
        raise HTTPException(503, str(e))
    await registrar_auditoria(db, "RADAR_APS_SINCRONIZADO", usuario=current, ip=ip_de(request),
                              tabela="radar_aps_resultado",
                              detalhe=f"{uf}: novos {r['novos']} revisados {r['revisados']}")
    return r
