import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import TimestampMixin, UUIDPkMixin

ACCOUNT_TYPES = ("checking", "credit_card", "cash")
INSTITUTIONS = ("nubank", "itau", "other")


class FinancialAccount(UUIDPkMixin, TimestampMixin, Base):
    """Conta corrente, cartão de crédito ou dinheiro, dentro de um workspace.

    ``type`` e ``institution`` são strings (não enum do Postgres) para que novos
    bancos/tipos entrem sem migração de enum; a validação fica nos schemas.
    """

    __tablename__ = "financial_accounts"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(80))
    type: Mapped[str] = mapped_column(String(20))
    institution: Mapped[str] = mapped_column(String(30))
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    # Titular: de quem é a conta. Lançamentos importados contam para essa pessoa, não para quem importou.
    owner_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
