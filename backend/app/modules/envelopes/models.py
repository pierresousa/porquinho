import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import UUIDPkMixin


class Envelope(UUIDPkMixin, Base):
    """Caixinha: parte do dinheiro separada para um tipo de gasto (manutenção da casa, carro…).

    É só uma marcação no Porquinho: o dinheiro continua nas contas. Guardar é uma despesa do mês
    (lançamento na conta virtual "Caixinhas"); gastos das categorias da caixinha saem dela e não do mês.
    """

    __tablename__ = "envelopes"

    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    name: Mapped[str] = mapped_column(String(60))
    icon: Mapped[str | None] = mapped_column(String(16))
    target_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    monthly_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    # Até quando chegar no alvo (opcional): define quanto guardar por mês.
    target_date: Mapped[dt.date | None] = mapped_column(Date)
    # Gastos das categorias da caixinha a partir desta data saem dela (antes disso, ficam no mês).
    start_date: Mapped[dt.date] = mapped_column(Date)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    archived_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


class EnvelopeCategory(Base):
    """Categoria cujos gastos saem da caixinha. Cada categoria vai para no máximo uma caixinha por espaço."""

    __tablename__ = "envelope_categories"
    __table_args__ = (UniqueConstraint("workspace_id", "category_id", name="uq_envelope_category_ws"),)

    envelope_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("envelopes.id", ondelete="CASCADE"), primary_key=True)
    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"), primary_key=True)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
