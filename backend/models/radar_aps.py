"""
Radar APS — base comparativa entre municípios.

Tabelas GLOBAIS (sem municipio_id), porque guardam só dado público e agregado: contagem de equipes por
classificação publicada pelo SIAPS, cadastro de municípios, população e malha do IBGE. Nenhum dado interno
de município cliente, de equipe identificada ou de cidadão entra aqui.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, Column, DateTime, Float, Index, Integer, String, Text, UniqueConstraint

from database import Base


class RadarApsMunicipio(Base):
    __tablename__ = "radar_aps_municipio"

    ibge6                = Column(String(6), primary_key=True)     # código usado pelo SIAPS
    ibge7                = Column(String(7), nullable=False, unique=True)
    nome                 = Column(String(120), nullable=False)
    uf                   = Column(String(2), nullable=False, index=True)
    regiao               = Column(String(20))                      # Norte, Nordeste…
    regiao_imediata      = Column(String(120))                     # IBGE (não é a região de saúde)
    regiao_intermediaria = Column(String(120))
    populacao            = Column(Integer)                         # estimativa do IBGE
    populacao_ano        = Column(Integer)
    atualizado_em        = Column(DateTime, default=datetime.utcnow, nullable=False)


class RadarApsRegiaoSaude(Base):
    """Região e macrorregião de saúde do município (Portal de Dados Abertos do SUS)."""
    __tablename__ = "radar_aps_regiao_saude"

    ibge6         = Column(String(6), primary_key=True)
    uf            = Column(String(2), nullable=False, index=True)
    regiao_co     = Column(String(10), nullable=False)
    regiao_nome   = Column(String(120), nullable=False)
    macro_co      = Column(String(10), nullable=False)
    macro_nome    = Column(String(120), nullable=False)
    atualizado_em = Column(DateTime, default=datetime.utcnow, nullable=False)


class RadarApsResultado(Base):
    """Contagens publicadas pelo SIAPS para um município em um quadrimestre. Nova versão só quando o MS
    muda o resultado; a anterior fica preservada (ativa=False)."""
    __tablename__ = "radar_aps_resultado"
    __table_args__ = (UniqueConstraint("ibge6", "quadrimestre", "versao", name="uq_radar_aps_resultado_versao"),
                      Index("ix_radar_aps_resultado_uf_quad", "uf", "quadrimestre", "ativa"))

    id            = Column(Integer, primary_key=True, autoincrement=True)
    ibge6         = Column(String(6), nullable=False)
    uf            = Column(String(2), nullable=False)
    quadrimestre  = Column(String(6), nullable=False)              # 2026Q2
    componentes   = Column(JSON, nullable=False)
    indicadores   = Column(JSON, nullable=False)
    dimensoes     = Column(JSON, nullable=False)
    versao        = Column(Integer, nullable=False, default=1)
    ativa         = Column(Boolean, nullable=False, default=True)
    hash          = Column(String(64), nullable=False)
    coletado_em   = Column(DateTime, default=datetime.utcnow, nullable=False)
    verificado_em = Column(DateTime, default=datetime.utcnow, nullable=False)


class RadarApsMalha(Base):
    """Contorno dos municípios da UF (IBGE, qualidade mínima), para o mapa."""
    __tablename__ = "radar_aps_malha"

    uf          = Column(String(2), primary_key=True)
    geojson     = Column(JSON, nullable=False)
    coletado_em = Column(DateTime, default=datetime.utcnow, nullable=False)


class RadarApsColeta(Base):
    """Registro de cada coleta (sucesso ou falha)."""
    __tablename__ = "radar_aps_coleta"

    id           = Column(Integer, primary_key=True, autoincrement=True)
    uf           = Column(String(2), nullable=False, index=True)
    iniciado_em  = Column(DateTime, default=datetime.utcnow, nullable=False)
    concluido_em = Column(DateTime)
    duracao_s    = Column(Float)
    sucesso      = Column(Boolean, nullable=False, default=False)
    resumo       = Column(JSON)
    erro         = Column(Text)
