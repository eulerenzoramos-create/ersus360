"""
Projeto de credenciamento da equipe de Saúde da Família Ribeirinha (eSFR) — regras em services/projeto_esfr_normas.py.

Dado interno do município (sempre com municipio_id). Só totais por comunidade: nenhum campo é para dado de cidadão.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, LargeBinary, String

from database import Base


class ProjetoEsfr(Base):
    __tablename__ = "projeto_esfr"

    id             = Column(Integer, primary_key=True, autoincrement=True)
    municipio_id   = Column(Integer, ForeignKey("municipios.id"), nullable=False, index=True)
    titulo         = Column(String(200), nullable=False)
    dados          = Column(JSON, nullable=False)                 # validado por services.projeto_esfr.Dados
    versao         = Column(Integer, nullable=False, default=1)   # sobe a cada gravação; evita um usuário apagar o do outro
    criado_por     = Column(String(200), nullable=True)
    criado_em      = Column(DateTime, default=datetime.utcnow, nullable=False)
    atualizado_por = Column(String(200), nullable=True)
    atualizado_em  = Column(DateTime, default=datetime.utcnow, nullable=False)
    excluido_em    = Column(DateTime, nullable=True)


class ProjetoEsfrFoto(Base):
    """Foto de unidade de apoio, embarcação, veículo ou UBS. Regravada em JPEG no servidor, sem os metadados do aparelho."""
    __tablename__ = "projeto_esfr_foto"

    id           = Column(Integer, primary_key=True, autoincrement=True)
    municipio_id = Column(Integer, ForeignKey("municipios.id"), nullable=False, index=True)
    projeto_id   = Column(Integer, ForeignKey("projeto_esfr.id"), nullable=False, index=True)
    alvo         = Column(String(20), nullable=False)             # "ubs" ou o id da unidade de apoio/transporte
    legenda      = Column(String(300), nullable=False)
    imagem       = Column(LargeBinary, nullable=False)
    enviado_por  = Column(String(200), nullable=True)
    enviado_em   = Column(DateTime, default=datetime.utcnow, nullable=False)
