"""
Radar APS — plano de ação do município (dado interno, sempre com municipio_id).

Separado de models/radar_aps.py de propósito: lá só há dado público e agregado de todos os municípios.
Nenhum campo é para dado de paciente; responsável é cargo ou servidor indicado pelo gestor.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Column, Date, DateTime, ForeignKey, Index, Integer, String, Text

from database import Base


class RadarApsAcao(Base):
    __tablename__ = "radar_aps_acao"
    __table_args__ = (Index("ix_radar_aps_acao_mun_status", "municipio_id", "status"),)

    id                  = Column(Integer, primary_key=True, autoincrement=True)
    municipio_id        = Column(Integer, ForeignKey("municipios.id"), nullable=False, index=True)
    chave               = Column(String(120), nullable=True)       # problema de origem; vazio = criada à mão
    ine                 = Column(String(10), nullable=True)        # vazio = ação do município
    equipe              = Column(String(200), nullable=True)
    tipo                = Column(String(20), nullable=True)
    unidade             = Column(String(200), nullable=True)
    indicador           = Column(String(200), nullable=True)
    categoria           = Column(String(200), nullable=True)       # categoria profissional
    problema            = Column(String(300), nullable=False)
    evidencia           = Column(Text, nullable=True)
    fonte               = Column(String(300), nullable=True)
    causa               = Column(Text, nullable=True)
    acao                = Column(Text, nullable=False)
    responsavel         = Column(String(200), nullable=True)
    prazo               = Column(Date, nullable=True)
    meta                = Column(Text, nullable=True)
    resultado_esperado  = Column(Text, nullable=True)
    prioridade          = Column(String(10), nullable=False, default="media")          # alta | media | baixa
    ritmo               = Column(String(15), nullable=False, default="mensal")         # semanal | mensal | quadrimestral
    capacitacao         = Column(String(200), nullable=True)       # tema da Academia ERSUS360
    status              = Column(String(20), nullable=False, default="nao_iniciada")   # + em_andamento | concluida | cancelada
    evidencia_conclusao = Column(Text, nullable=True)
    concluido_em        = Column(DateTime, nullable=True)
    criado_por          = Column(String(200), nullable=True)
    criado_em           = Column(DateTime, default=datetime.utcnow, nullable=False)
    atualizado_por      = Column(String(200), nullable=True)
    atualizado_em       = Column(DateTime, default=datetime.utcnow, nullable=False)
    excluido_em         = Column(DateTime, nullable=True)


class RadarApsAcompanhamento(Base):
    """Cada registro de andamento. Não é editado nem apagado: é o histórico da ação."""
    __tablename__ = "radar_aps_acompanhamento"

    id           = Column(Integer, primary_key=True, autoincrement=True)
    municipio_id = Column(Integer, ForeignKey("municipios.id"), nullable=False, index=True)
    acao_id      = Column(Integer, ForeignKey("radar_aps_acao.id"), nullable=False, index=True)
    status       = Column(String(20), nullable=False)
    texto        = Column(Text, nullable=False)
    por          = Column(String(200), nullable=True)
    em           = Column(DateTime, default=datetime.utcnow, nullable=False)
