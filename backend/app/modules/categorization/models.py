import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import TimestampMixin, UUIDPkMixin


class CategorizationRule(UUIDPkMixin, TimestampMixin, Base):
    """Regra aprendida: "estabelecimento X → categoria Y" dentro de um workspace.

    - ``exact``: a chave do estabelecimento é igual ao ``pattern``.
    - ``contains``: a chave contém o ``pattern`` (gerada quando várias variações
      do mesmo nome recebem a mesma categoria).

    ``category_kind`` separa ganhos de despesas: "Uber" pode ser Transporte
    (despesa) e Atividade Extra (ganho) ao mesmo tempo.
    """

    __tablename__ = "categorization_rules"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id", "match_type", "category_kind", "pattern",
            name="uq_categorization_rules_workspace_match",
        ),
    )

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    match_type: Mapped[str] = mapped_column(String(10))
    category_kind: Mapped[str] = mapped_column(String(10))
    pattern: Mapped[str] = mapped_column(String(120))
    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"))
    confirmations: Mapped[int] = mapped_column(Integer, default=0)
    corrections: Mapped[int] = mapped_column(Integer, default=0)
    hits: Mapped[int] = mapped_column(Integer, default=0)
    confidence: Mapped[Decimal] = mapped_column(Numeric(4, 3))
    last_used_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class CategorizationFeedback(UUIDPkMixin, Base):
    """Histórico de cada confirmação/correção — base para medir a precisão."""

    __tablename__ = "categorization_feedback"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    transaction_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("transactions.id", ondelete="SET NULL")
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    merchant_key: Mapped[str] = mapped_column(String(120))
    suggested_category_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL")
    )
    final_category_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL")
    )
    action: Mapped[str] = mapped_column(String(12))  # confirmed | corrected | new
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
