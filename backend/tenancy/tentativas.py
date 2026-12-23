"""
Proteção do login contra tentativas repetidas, a partir da própria auditoria (vale após reinício do servidor).

- mesma conta + mesma origem: a partir de 5 erros em 15 min, espera de 1, 2, 4, 8 e no máximo 15 min;
- mesma conta, qualquer origem: 20 erros → 15 min (ataque distribuído);
- mesma origem, qualquer conta: 50 erros → 15 min (teste de várias contas).
O bloqueio é sempre temporário: ninguém consegue travar a conta de outra pessoa em definitivo.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import weakref
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from models.usuario import AuditLog

JANELA = timedelta(minutes=15)
LIMITE_CONTA_ORIGEM = 5
LIMITE_CONTA = 20
LIMITE_ORIGEM = 50

_travas: "weakref.WeakValueDictionary[str, asyncio.Lock]" = weakref.WeakValueDictionary()


def chave_login(digitado: str | None) -> str:
    """Identificação usada na contagem e na auditoria. O que não é e-mail pode ser CPF ou uma senha
    digitada no campo errado: grava só um resumo irreversível."""
    v = (digitado or "").strip().lower()[:200]
    if "@" in v or not v:
        return v
    return "nao-email#" + hmac.new(settings.SECRET_KEY.encode(), v.encode(), hashlib.sha256).hexdigest()[:16]


def trava(chave: str) -> asyncio.Lock:
    """Tentativas simultâneas na mesma conta são tratadas uma por vez (senão todas passariam pela contagem)."""
    lock = _travas.get(chave)
    if lock is None:
        lock = _travas[chave] = asyncio.Lock()
    return lock


async def _falhas(db: AsyncSession, desde: datetime, acao: str, *cond) -> tuple[int, datetime | None]:
    n, ultima = (await db.execute(select(func.count(AuditLog.id), func.max(AuditLog.criado_em)).where(
        AuditLog.acao == acao, AuditLog.criado_em >= desde, *cond))).one()
    return n, ultima


def _restante(ultima: datetime | None, espera: timedelta) -> int:
    return max(0, int((ultima + espera - datetime.utcnow()).total_seconds()) + 1) if ultima else 0


async def segundos_bloqueio(db: AsyncSession, chave: str, ip: str | None) -> int:
    """Quantos segundos faltam para aceitar nova tentativa (0 = liberado)."""
    inicio = datetime.utcnow() - JANELA
    conta, origem = AuditLog.usuario_login == chave, AuditLog.ip_origem == ip
    # um acesso certo zera a contagem daquela conta naquela origem
    ok = (await db.execute(select(func.max(AuditLog.criado_em)).where(
        AuditLog.acao == "LOGIN", conta, origem, AuditLog.criado_em >= inicio))).scalar_one_or_none()
    n, ultima = await _falhas(db, max(ok, inicio) if ok else inicio, "LOGIN_FALHA", conta, origem)
    espera = 0
    if n >= LIMITE_CONTA_ORIGEM:
        espera = _restante(ultima, min(JANELA, timedelta(minutes=2 ** min(n - LIMITE_CONTA_ORIGEM, 4))))
    n, ultima = await _falhas(db, inicio, "LOGIN_FALHA", conta)
    if n >= LIMITE_CONTA:
        espera = max(espera, _restante(ultima, JANELA))
    if ip:
        n, ultima = await _falhas(db, inicio, "LOGIN_FALHA", origem)
        if n >= LIMITE_ORIGEM:
            espera = max(espera, _restante(ultima, JANELA))
    return espera


async def senha_atual_bloqueada(db: AsyncSession, login: str) -> bool:
    """Erros repetidos ao confirmar a senha atual (sessão aberta usada por outra pessoa)."""
    n, _ = await _falhas(db, datetime.utcnow() - JANELA, "USUARIO_SENHA_PROPRIA_FALHA", AuditLog.usuario_login == login)
    return n >= LIMITE_CONTA_ORIGEM


async def bloqueio_ja_registrado(db: AsyncSession, chave: str, ip: str | None) -> bool:
    """Evita encher a auditoria: um registro de bloqueio por minuto, por conta e origem."""
    n, _ = await _falhas(db, datetime.utcnow() - timedelta(minutes=1), "LOGIN_BLOQUEADO",
                         AuditLog.usuario_login == chave, AuditLog.ip_origem == ip)
    return n > 0
