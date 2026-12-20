"""
Router: Radar APS, área pública — SEM login, só leitura e só dado agregado que o SIAPS e o IBGE já publicam.

  GET /api/publico/radar-aps/ranking           ranking da UF por quadrimestre e recorte
  GET /api/publico/radar-aps/estados           comparação entre os estados coletados
  GET /api/publico/radar-aps/nacional          municípios de todos os estados coletados, em páginas
  GET /api/publico/radar-aps/municipio/{mun}   histórico e indicadores de um município
  GET /api/publico/radar-aps/malha             contorno dos municípios da UF
  GET /api/publico/radar-aps/metodologia       como o índice é calculado

Nasce DESLIGADA: só responde com RADAR_APS_PUBLICO=1 no ambiente (decisão da gestão). Lê apenas as tabelas radar_aps_*,
que não têm equipe identificada, dado interno de município cliente nem cidadão. Não recebe nem guarda dado do visitante.
As respostas ficam em memória por alguns minutos, para o acesso aberto não pesar no banco.
"""
from __future__ import annotations

import os
import time
from typing import Awaitable, Callable, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from services import radar_aps as radar
from services import radar_aps_coleta as coleta
from services import radar_aps_nacional as nacional

VALIDADE_S, MAXIMO = 600, 60
_guardado: dict[tuple, tuple[float, dict]] = {}


def aberto() -> bool:
    return os.getenv("RADAR_APS_PUBLICO", "").strip().lower() in ("1", "true", "sim")


async def _exigir_aberto(response: Response) -> None:
    if not aberto():
        raise HTTPException(404, "A área pública do Radar APS não está aberta")
    response.headers["Cache-Control"] = f"public, max-age={VALIDADE_S}"


router = APIRouter(prefix="/api/publico/radar-aps", tags=["Radar APS público"], dependencies=[Depends(_exigir_aberto)])


async def _com_memoria(chave: tuple, montar: Callable[[], Awaitable[dict | None]]) -> dict | None:
    agora = time.monotonic()
    v = _guardado.get(chave)
    if v and v[0] > agora:
        return v[1]
    r = await montar()
    if r is not None:
        if len(_guardado) >= MAXIMO:
            _guardado.pop(next(iter(_guardado)))                     # sai a mais antiga, e não todas
        _guardado.pop(chave, None)
        _guardado[chave] = (agora + VALIDADE_S, r)
    return r


def _uf(uf: Optional[str] = Query(None, pattern="^[A-Z]{2}$")) -> str:
    """Só estados habilitados; sem escolha, o Amazonas (piloto) ou o primeiro."""
    ufs = coleta.ufs_habilitadas()
    if not ufs or (uf and uf not in ufs):
        raise HTTPException(404, "Estado ainda não disponível no Radar APS")
    return uf or ("AM" if "AM" in ufs else ufs[0])


async def _ranking(db: AsyncSession, uf: str, quad: str | None, recorte: str, porte: str | None, regiao: str | None,
                   regiao_saude: str | None = None, macro: str | None = None) -> dict:
    async def montar() -> dict:
        r = await radar.ranking(db, uf, "", quad, recorte, porte, regiao, regiao_saude, macro)
        r.pop("ultima_tentativa_falhou", None)                       # situação interna da coleta
        return {**r, "municipios": [{k: v for k, v in m.items() if k != "do_usuario"} for m in r["municipios"]]}
    return await _com_memoria(("ranking", uf, quad, recorte, porte, regiao, regiao_saude, macro), montar)  # type: ignore[return-value]


@router.get("/ranking")
async def ranking(
    uf: str = Depends(_uf), quadrimestre: Optional[str] = Query(None, pattern=r"^\d{4}Q[1-3]$"),
    recorte: Literal["geral", "vinculo", "qualidade", "bucal", "emulti"] = "geral",
    porte: Optional[Literal["ate20", "ate50", "ate100", "acima100"]] = None,
    regiao: Optional[str] = Query(None, max_length=120), regiao_saude: Optional[str] = Query(None, pattern=r"^\d{1,10}$"),
    macro: Optional[str] = Query(None, pattern=r"^\d{1,10}$"), db: AsyncSession = Depends(get_db)):
    if quadrimestre or regiao or regiao_saude or macro:                                       # valor inexistente não vira consulta nova ao banco
        base = await _ranking(db, uf, None, "geral", None, None)
        if (quadrimestre and quadrimestre not in {q["id"] for q in base["quadrimestres"]}) or (regiao and regiao not in base["regioes"]) \
                or (regiao_saude and regiao_saude not in {x["id"] for x in base["regioes_saude"]}) \
                or (macro and macro not in {x["id"] for x in base["macros"]}):
            raise HTTPException(404, "Sem dados para este filtro")
    return await _ranking(db, uf, quadrimestre, recorte, porte, regiao, regiao_saude, macro)


async def _quad(quadrimestre: Optional[str] = Query(None, pattern=r"^\d{4}Q[1-3]$"), db: AsyncSession = Depends(get_db)) -> str | None:
    """Só quadrimestre que existe: valor inventado não ocupa a memória nem vira cálculo."""
    if quadrimestre:
        async def montar() -> dict:
            return {"ids": await nacional._quadrimestres(db, coleta.ufs_habilitadas())}
        if quadrimestre not in (await _com_memoria(("quadrimestres",), montar))["ids"]:
            raise HTTPException(404, "Sem dados para este quadrimestre")
    return quadrimestre


def _sem_sessao(r: dict, lista: str) -> dict:
    return {**{k: v for k, v in r.items() if k != "meu_municipio"},
            lista: [{k: v for k, v in x.items() if k != "do_usuario"} for x in r[lista]]}


@router.get("/estados")
async def estados(quadrimestre: Optional[str] = Depends(_quad),
                  recorte: Literal["geral", "vinculo", "qualidade", "bucal", "emulti"] = "geral",
                  db: AsyncSession = Depends(get_db)):
    async def montar() -> dict:
        return _sem_sessao(await nacional.estados(db, "", quadrimestre, recorte), "estados")
    return await _com_memoria(("estados", quadrimestre, recorte), montar)


@router.get("/nacional")
async def nacional_municipios(
    quadrimestre: Optional[str] = Depends(_quad),
    recorte: Literal["geral", "vinculo", "qualidade", "bucal", "emulti"] = "geral",
    porte: Optional[Literal["ate20", "ate50", "ate100", "acima100"]] = None,
    regiao_pais: Optional[Literal["Norte", "Nordeste", "Centro-Oeste", "Sudeste", "Sul"]] = None,
    busca: Optional[str] = Query(None, max_length=60), pagina: int = Query(1, ge=1, le=200),
    db: AsyncSession = Depends(get_db)):
    async def montar() -> dict:
        return _sem_sessao(await nacional.municipios(db, "", quadrimestre, recorte, porte, regiao_pais, busca, pagina), "municipios")
    if busca or pagina > 3:                                          # quase nunca se repetem: não tomam o lugar das telas mais vistas
        return await montar()
    return await _com_memoria(("nacional", quadrimestre, recorte, porte, regiao_pais, pagina), montar)


@router.get("/municipio/{mun}")
async def municipio(mun: str = Path(pattern=r"^\d{7}$"), db: AsyncSession = Depends(get_db)):
    r = await _com_memoria(("municipio", mun), lambda: radar.municipio(db, mun))
    if r is None or r["uf"] not in coleta.ufs_habilitadas():
        raise HTTPException(404, "Município ainda não disponível no Radar APS")
    return r


@router.get("/malha")
async def malha(uf: str = Depends(_uf), db: AsyncSession = Depends(get_db)):
    g = await _com_memoria(("malha", uf), lambda: radar.malha(db, uf))
    if g is None:
        raise HTTPException(404, "Mapa ainda não disponível para este estado")
    return g


@router.get("/metodologia")
async def metodologia():
    return radar.metodologia()
