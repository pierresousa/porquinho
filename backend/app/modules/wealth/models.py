import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import UUIDPkMixin

MONEY = Numeric(16, 2)


class NetWorthSnapshot(UUIDPkMixin, Base):
    """Foto mensal do patrimônio (atualizada sempre que a página é aberta no mês)."""

    __tablename__ = "net_worth_snapshots"
    __table_args__ = (UniqueConstraint("workspace_id", "month", name="uq_net_worth_snapshots_workspace_month"),)

    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    month: Mapped[dt.date] = mapped_column(Date)
    reserve: Mapped[Decimal] = mapped_column(MONEY)
    stocks: Mapped[Decimal] = mapped_column(MONEY)
    crypto: Mapped[Decimal] = mapped_column(MONEY)
    goods: Mapped[Decimal] = mapped_column(MONEY, default=0, server_default="0")
    cash: Mapped[Decimal] = mapped_column(MONEY, default=0, server_default="0")
    debts: Mapped[Decimal] = mapped_column(MONEY)
    total: Mapped[Decimal] = mapped_column(MONEY)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class WealthAsset(UUIDPkMixin, Base):
    """Bem cadastrado à mão: carro, moto, apartamento, casa, terreno…"""

    __tablename__ = "wealth_assets"

    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # carro | moto | apartamento | casa | terreno | outro
    name: Mapped[str] = mapped_column(String(80))
    value: Mapped[Decimal] = mapped_column(MONEY)  # quanto vale hoje (estimativa)
    purchase_value: Mapped[Decimal | None] = mapped_column(MONEY)  # custo de aquisição (para o IR)
    purchase_date: Mapped[dt.date | None] = mapped_column(Date)
    financing_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("financings.id", ondelete="SET NULL"))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
