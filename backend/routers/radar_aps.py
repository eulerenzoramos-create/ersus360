"""
Router: Radar APS — comparação entre municípios com dados públicos e agregados.

  GET  /api/radar-aps/ranking            ranking da UF por quadrimestre e recorte
  GET  /api/radar-aps/municipio/{mun}    histórico e indicadores de um município
  GET  /api/radar-aps/malha              contorno dos municípios da UF (IBGE)
  GET  /api/radar-aps/metodologia        como o índice é calculado
  GET  /api/radar-aps/painel             painel do município da sessão (área restrita)
  GET  /api/radar-aps/equipe/{ine}       ficha da equipe do município da sessão (área restrita)
  GET  /api/radar-aps/vinculo            cálculo do vínculo por equipe, cenários e causas (área restrita)
  GET  /api/radar-aps/vinculo/{ine}/simular   simulação livre, nada é gravado (área restrita)
  GET  /api/radar-aps/bucal              produção, dentistas e registros da saúde bucal (área restrita)
  GET  /api/radar-aps/auditoria          alertas automáticos do município (área restrita)
  POST /api/radar-aps/sincronizar        consulta as fontes públicas agora

Exige login e município na sessão. Ranking, município e malha trazem outros municípios de propósito: é dado público do SIAPS
e do IBGE (mesmo padrão `mun` do comparativo da Vigilância). Eles leem só as tabelas
radar_aps_*. As rotas de área restrita leem dados internos e usam sempre o município da sessão.
"""
from __future__ import annotations

from typing import Annotated, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from routers.auth import ip_de
from routers.fns_previsao import _pode_editar
from services import radar_aps as radar
from services import radar_aps_auditoria as auditoria_aps
from services import radar_aps_bucal as bucal_aps
from services import radar_aps_coleta as coleta
from services import radar_aps_painel as interno
from services import radar_aps_vinculo as vinculo_aps
from tenancy.auditoria import registrar_auditoria
from tenancy.escopo import SessaoMunicipal

router = APIRouter(prefix="/api/radar-aps", tags=["Radar APS"])

UF = Query("AM", pattern="^[A-Z]{2}$")


@router.get("/ranking")
async def ranking(
    current: SessaoMunicipal, uf: str = UF,
    quadrimestre: Optional[str] = Query(None, pattern=r"^\d{4}Q[1-3]$"),
    recorte: Literal["geral", "vinculo", "qualidade", "bucal", "emulti"] = "geral",
    porte: Optional[Literal["ate20", "ate50", "ate100", "acima100"]] = None,
    regiao: Optional[str] = Query(None, max_length=120), db: AsyncSession = Depends(get_db)):
    return await radar.ranking(db, uf, current.municipio_ibge, quadrimestre, recorte, porte, regiao)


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
