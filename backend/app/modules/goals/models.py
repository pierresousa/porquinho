import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import UUIDPkMixin


class SavingsGoal(UUIDPkMixin, Base):
    """Objetivo com prazo: juntar ``target_amount`` até ``target_date``."""

    __tablename__ = "savings_goals"

    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    name: Mapped[str] = mapped_column(String(80))
    icon: Mapped[str | None] = mapped_column(String(16))
    target_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    target_date: Mapped[dt.date] = mapped_column(Date)
    saved_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0, server_default="0")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    achieved_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
