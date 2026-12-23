"""Revogação de sessões. Conferida pelo guard a cada requisição, além da assinatura e da validade do token."""
from __future__ import annotations

import hashlib
import time
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from models.seguranca import SessaoCorte, SessaoRevogada


def agora_ms() -> int:
    return time.time_ns() // 1_000_000


def _resumo(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def sessao_revogada(db: AsyncSession, token: str, payload: dict) -> bool:
    if (await db.execute(select(SessaoRevogada.id).where(SessaoRevogada.token_hash == _resumo(token)))).first():
        return True
    corte = (await db.execute(
        select(SessaoCorte.valido_apos_ms).where(SessaoCorte.usuario_login == payload["sub"]))).scalar_one_or_none()
    # Token sem "emi" foi emitido antes desta versão: só cai se houver corte para o usuário.
    return corte is not None and int(payload.get("emi") or 0) < corte


async def revogar_token(db: AsyncSession, token: str, payload: dict) -> None:
    await db.execute(delete(SessaoRevogada).where(SessaoRevogada.expira_em < datetime.utcnow()))
    db.add(SessaoRevogada(token_hash=_resumo(token), usuario_login=payload["sub"][:200],
                          expira_em=datetime.utcfromtimestamp(payload["exp"])))
    try:
        await db.commit()
    except IntegrityError:   # sair duas vezes com o mesmo token
        await db.rollback()


async def encerrar_sessoes(db: AsyncSession, login: str, motivo: str) -> None:
    """Derruba todas as sessões abertas do usuário. Entra na transação de quem chama (sem commit próprio)."""
    corte = (await db.execute(select(SessaoCorte).where(SessaoCorte.usuario_login == login))).scalar_one_or_none()
    if corte is None:
        db.add(SessaoCorte(usuario_login=login, valido_apos_ms=agora_ms(), motivo=motivo))
    else:
        corte.valido_apos_ms, corte.motivo = agora_ms(), motivo
