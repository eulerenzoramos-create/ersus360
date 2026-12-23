"""Sessões: revogação individual (sair) e corte por usuário (troca de senha, bloqueio)."""
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class SessaoRevogada(Base):
    """Token encerrado antes do vencimento. Guarda só o resumo (SHA-256), nunca o token."""
    __tablename__ = "seg_sessao_revogada"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    usuario_login: Mapped[str] = mapped_column(String(200))
    expira_em: Mapped[datetime] = mapped_column(DateTime, index=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class SessaoCorte(Base):
    """Tokens do usuário emitidos antes de `valido_apos_ms` deixam de valer (inclui contas de sistema)."""
    __tablename__ = "seg_sessao_corte"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    usuario_login: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    valido_apos_ms: Mapped[int] = mapped_column(BigInteger)
    motivo: Mapped[str] = mapped_column(String(60))
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
