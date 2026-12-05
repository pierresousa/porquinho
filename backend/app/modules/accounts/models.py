import datetime as dt
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, SmallInteger, String, func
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
    # Cartão: limite e dia de vencimento da fatura (opcionais).
    card_limit: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    card_due_day: Mapped[int | None] = mapped_column(SmallInteger)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AccountBalance(UUIDPkMixin, Base):
    """Foto do saldo de uma conta no fim de um dia (informada ou lida do extrato)."""

    __tablename__ = "account_balances"

    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("financial_accounts.id", ondelete="CASCADE"), index=True)
    date: Mapped[dt.date] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    source: Mapped[str] = mapped_column(String(10))  # manual | statement
    import_batch_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("import_batches.id", ondelete="CASCADE"))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AccountShare(Base):
    """Conta que aparece também em outro grupo (além do espaço onde ela mora).

    A conta continua uma só: os mesmos lançamentos e saldo, vistos de vários lugares.
    """

    __tablename__ = "account_shares"

    account_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("financial_accounts.id", ondelete="CASCADE"), primary_key=True
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
