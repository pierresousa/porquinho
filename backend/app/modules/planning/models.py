import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import Boolean, Date, ForeignKey, Numeric, SmallInteger, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import TimestampMixin, UUIDPkMixin


class RecurringBill(UUIDPkMixin, TimestampMixin, Base):
    """Conta fixa (aluguel, luz, internet…). Entra na projeção de gastos dos próximos meses.

    O valor é uma estimativa mensal; vale de ``start_month`` até ``end_month`` (inclusive).
    """

    __tablename__ = "recurring_bills"

    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    description: Mapped[str] = mapped_column(String(120))
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"))
    day_of_month: Mapped[int] = mapped_column(SmallInteger)
    start_month: Mapped[dt.date] = mapped_column(Date)
    end_month: Mapped[dt.date | None] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))

    def applies_to(self, month: dt.date) -> bool:
        return self.is_active and self.start_month <= month and (self.end_month is None or month <= self.end_month)


class BillSuggestionDismissal(UUIDPkMixin, Base):
    """Sugestão de conta fixa que a pessoa disse que não é conta fixa (não sugerir de novo)."""

    __tablename__ = "bill_suggestion_dismissals"

    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    key: Mapped[str] = mapped_column(String(80))
