"""
Router: Radar APS — comparação entre municípios com dados públicos e agregados.

  GET  /api/radar-aps/ranking            ranking da UF por quadrimestre e recorte
  GET  /api/radar-aps/municipio/{mun}    histórico e indicadores de um município
  GET  /api/radar-aps/malha              contorno dos municípios da UF (IBGE)
  GET  /api/radar-aps/metodologia        como o índice é calculado
  POST /api/radar-aps/sincronizar        consulta as fontes públicas agora

Exige login e município na sessão. As respostas trazem outros municípios de propósito: é dado público do SIAPS
e do IBGE (mesmo padrão `mun` do comparativo da Vigilância). Só as tabelas radar_aps_* são lidas aqui; nada das
tabelas internas de município.
"""
from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from routers.auth import ip_de
from routers.fns_previsao import _pode_editar
from services import radar_aps as radar
from services import radar_aps_coleta as coleta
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
