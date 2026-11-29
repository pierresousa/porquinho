import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, UniqueConstraint, func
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
    debts: Mapped[Decimal] = mapped_column(MONEY)
    total: Mapped[Decimal] = mapped_column(MONEY)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
