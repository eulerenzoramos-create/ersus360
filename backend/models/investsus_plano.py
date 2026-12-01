"""
InvestSUS — plano de trabalho lido do portal e simulação interna de distribuição.

  - PlanoInvestSUSLeitura: fotografia do que o InvestSUS mostrou (dado oficial, só leitura). Só acrescenta.
  - PlanoSimulacao: cenário interno do município (ação × natureza). Nunca é enviado ao InvestSUS nem
    entra em totais, execução financeira ou plano oficial.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class PlanoInvestSUSLeitura(Base):
    __tablename__ = "is_plano_leituras"
    __table_args__ = (Index("ix_is_plano_leit_mun_prop", "municipio_id", "proposta_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    municipio_id: Mapped[int] = mapped_column(ForeignKey("municipios.id"), index=True)
    proposta_id: Mapped[int] = mapped_column(ForeignKey("is_propostas.id"), index=True)
    lida_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    lida_por: Mapped[str | None] = mapped_column(String(150), nullable=True)
    conteudo: Mapped[dict] = mapped_column(JSON)            # normalizado por services/investsus_plano.py
    bruto: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # resposta do portal sem dado pessoal


class PlanoSimulacao(Base):
    __tablename__ = "is_plano_simulacoes"
    __table_args__ = (Index("ix_is_plano_sim_mun_prop", "municipio_id", "proposta_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    municipio_id: Mapped[int] = mapped_column(ForeignKey("municipios.id"), index=True)
    proposta_id: Mapped[int] = mapped_column(ForeignKey("is_propostas.id"), index=True)
    nome: Mapped[str] = mapped_column(String(120))
    observacao: Mapped[str | None] = mapped_column(Text, nullable=True)
    linhas: Mapped[list] = mapped_column(JSON)              # [{id_oficial, acao, grupo, quadro, origem, valores: {natureza: R$}}]
    versao: Mapped[int] = mapped_column(Integer, default=1)  # trava de edição simultânea
    arquivada: Mapped[bool] = mapped_column(Boolean, default=False)
    criado_por: Mapped[str | None] = mapped_column(String(150), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    atualizado_por: Mapped[str | None] = mapped_column(String(150), nullable=True)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
