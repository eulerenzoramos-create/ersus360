"""Model: licenciamento por módulo do ERSUS360 2.0 (municipio_modulo).

Regra de compatibilidade: município SEM nenhuma linha nesta tabela tem todos os
módulos liberados (é o caso de todos os municípios que já usavam o sistema).
Basta cadastrar a primeira linha para o licenciamento passar a valer para aquele
município. Nada é apagado de outras tabelas quando um módulo é desativado.
"""
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class MunicipioModulo(Base):
    __tablename__ = "municipio_modulo"
    __table_args__ = (UniqueConstraint("municipio_id", "modulo", name="uq_municipio_modulo"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    municipio_id: Mapped[int] = mapped_column(Integer, ForeignKey("municipios.id"), nullable=False, index=True)
    modulo: Mapped[str] = mapped_column(String(30), nullable=False)        # chave de tenancy.modulos.MODULOS
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    inicio: Mapped[date | None] = mapped_column(Date, nullable=True)       # vazio = desde sempre
    fim: Mapped[date | None] = mapped_column(Date, nullable=True)          # vazio = sem prazo
    atualizado_por: Mapped[str | None] = mapped_column(String(120), nullable=True)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
