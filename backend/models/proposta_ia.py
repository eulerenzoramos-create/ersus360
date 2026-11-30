"""
Agente Especialista em Propostas — elaboração da proposta do InvestSUS com IA.

  - PropostaIA: uma elaboração por (município, proposta do InvestSUS). Guarda os campos, metas, plano de aplicação,
    informações declaradas, documentos, diligências e a última validação. Nada aqui altera a proposta oficial
    (is_propostas) nem é enviado ao InvestSUS.
  - PropostaIAVersao: fotografia de cada alteração (IA ou pessoa), com fontes usadas. Só acrescenta.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class PropostaIA(Base):
    __tablename__ = "is_propostas_ia"
    __table_args__ = (Index("ix_is_prop_ia_mun_prop", "municipio_id", "proposta_id", unique=True),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    municipio_id: Mapped[int] = mapped_column(ForeignKey("municipios.id"), index=True)
    proposta_id: Mapped[int] = mapped_column(ForeignKey("is_propostas.id"), index=True)
    regra: Mapped[str] = mapped_column(String(40))                      # chave em services/propostas_normas.REGRAS
    # em_elaboracao | gerando | em_revisao | aprovada
    estado: Mapped[str] = mapped_column(String(20), default="em_elaboracao")
    versao: Mapped[int] = mapped_column(Integer, default=1)
    campos: Mapped[dict | None] = mapped_column(JSON, nullable=True)    # {chave: {texto, origem, limite, avisos}}
    metas: Mapped[list | None] = mapped_column(JSON, nullable=True)
    plano: Mapped[list | None] = mapped_column(JSON, nullable=True)     # plano de aplicação [{natureza, descricao, finalidade, valor}]
    declaracoes: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # o que só o município sabe
    documentos: Mapped[dict | None] = mapped_column(JSON, nullable=True)   # {codigo: {situacao, referencia, data}}
    diligencias: Mapped[list | None] = mapped_column(JSON, nullable=True)
    pendencias_ia: Mapped[list | None] = mapped_column(JSON, nullable=True)
    validacao: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    contexto: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # diagnóstico usado na última geração
    modelo_ia: Mapped[str | None] = mapped_column(String(60), nullable=True)
    erro_geracao: Mapped[str | None] = mapped_column(Text, nullable=True)
    geracao_iniciada_em: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    criado_por: Mapped[str | None] = mapped_column(String(150), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    atualizado_por: Mapped[str | None] = mapped_column(String(150), nullable=True)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    aprovado_por: Mapped[str | None] = mapped_column(String(150), nullable=True)
    aprovado_em: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    nota_aprovacao: Mapped[str | None] = mapped_column(Text, nullable=True)


class PropostaIAVersao(Base):
    __tablename__ = "is_propostas_ia_versoes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    municipio_id: Mapped[int] = mapped_column(ForeignKey("municipios.id"), index=True)
    elaboracao_id: Mapped[int] = mapped_column(ForeignKey("is_propostas_ia.id"), index=True)
    versao: Mapped[int] = mapped_column(Integer)
    autor: Mapped[str | None] = mapped_column(String(150), nullable=True)
    origem: Mapped[str] = mapped_column(String(20))                     # ia | pessoa | sistema
    evento: Mapped[str] = mapped_column(String(300))
    conteudo: Mapped[dict] = mapped_column(JSON)                        # campos, metas, plano, declaracoes, documentos
    fontes: Mapped[list | None] = mapped_column(JSON, nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
