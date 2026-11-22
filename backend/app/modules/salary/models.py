import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import Boolean, Date, ForeignKey, Numeric, SmallInteger, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import TimestampMixin, UUIDPkMixin


class SalaryPromise(UUIDPkMixin, TimestampMixin, Base):
    """Renda recorrente esperada ("promessa de salário").

    Vale de ``start_month`` até ``end_month`` (inclusive; nulo = sem fim).
    Os meses são guardados como o dia 1 do mês.
    """

    __tablename__ = "salary_promises"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    description: Mapped[str] = mapped_column(String(120))
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"))
    day_of_month: Mapped[int] = mapped_column(SmallInteger)
    start_month: Mapped[dt.date] = mapped_column(Date)
    end_month: Mapped[dt.date | None] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))

    def applies_to(self, month: dt.date) -> bool:
        return (
            self.is_active
            and self.start_month <= month
            and (self.end_month is None or month <= self.end_month)
        )
