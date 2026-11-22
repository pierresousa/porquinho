import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, SmallInteger, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import TimestampMixin, UUIDPkMixin


class EmergencyReserve(Base):
    """Configuração da reserva de emergência (uma por workspace)."""

    __tablename__ = "emergency_reserves"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True
    )
    target_months: Mapped[int] = mapped_column(SmallInteger, default=6)
    # Se preenchido, substitui "meses × gasto mensal".
    target_amount_override: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ReserveMovement(UUIDPkMixin, Base):
    """Aporte (valor positivo) ou resgate (negativo) da reserva."""

    __tablename__ = "reserve_movements"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    date: Mapped[dt.date] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    note: Mapped[str | None] = mapped_column(String(200))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class StockPosition(UUIDPkMixin, TimestampMixin, Base):
    """Provisionado para o módulo de ações (ainda sem telas nem cotações)."""

    __tablename__ = "stock_positions"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    ticker: Mapped[str] = mapped_column(String(12))
    quantity: Mapped[Decimal] = mapped_column(Numeric(20, 6))
    average_price: Mapped[Decimal] = mapped_column(Numeric(14, 4))
