import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import Boolean, Date, ForeignKey, Numeric, SmallInteger, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.shared.models import TimestampMixin, UUIDPkMixin

MONEY = Numeric(14, 2)
PCT = Numeric(10, 6)


class Financing(UUIDPkMixin, TimestampMixin, Base):
    """Financiamento em aberto (imobiliário, veículo…). Não guarda dados pessoais do contrato."""

    __tablename__ = "financings"

    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    name: Mapped[str] = mapped_column(String(80))
    lender: Mapped[str | None] = mapped_column(String(60))
    system: Mapped[str] = mapped_column(String(10))  # price | sac
    principal: Mapped[Decimal] = mapped_column(MONEY)
    annual_rate: Mapped[Decimal] = mapped_column(PCT)  # % a.a. nominal
    term_months: Mapped[int] = mapped_column(SmallInteger)
    signed_on: Mapped[dt.date | None] = mapped_column(Date)
    first_due: Mapped[dt.date] = mapped_column(Date)
    index_name: Mapped[str | None] = mapped_column(String(10))  # TR, IPCA…
    index_monthly_pct: Mapped[Decimal] = mapped_column(PCT, default=0, server_default=text("0"))
    monthly_fees: Mapped[Decimal] = mapped_column(MONEY, default=0, server_default=text("0"))
    property_value: Mapped[Decimal | None] = mapped_column(MONEY)
    down_payment: Mapped[Decimal | None] = mapped_column(MONEY)  # entrada (inclui FGTS usado na compra)
    cet_pct: Mapped[Decimal | None] = mapped_column(PCT)
    source: Mapped[str] = mapped_column(String(10), default="manual", server_default="manual")
    notes: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))

    entries: Mapped[list["FinancingEntry"]] = relationship(
        back_populates="financing", cascade="all, delete-orphan", order_by="FinancingEntry.due_date"
    )


class FinancingEntry(UUIDPkMixin, TimestampMixin, Base):
    """Prestação (importada) ou amortização extraordinária."""

    __tablename__ = "financing_entries"
    __table_args__ = (UniqueConstraint("financing_id", "key", name="uq_financing_entries_financing_id_key"),)

    financing_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("financings.id", ondelete="CASCADE"), index=True)
    key: Mapped[str] = mapped_column(String(40))  # dedup: "installment:4" / "extra:2026-11-16:289.52"
    kind: Mapped[str] = mapped_column(String(12))  # installment | grace | extra
    source: Mapped[str] = mapped_column(String(10), default="import", server_default="import")
    number: Mapped[int | None] = mapped_column(SmallInteger)
    term: Mapped[int | None] = mapped_column(SmallInteger)
    due_date: Mapped[dt.date] = mapped_column(Date)
    amortization: Mapped[Decimal] = mapped_column(MONEY, default=0)
    interest: Mapped[Decimal] = mapped_column(MONEY, default=0)
    correction: Mapped[Decimal] = mapped_column(MONEY, default=0)
    insurance: Mapped[Decimal] = mapped_column(MONEY, default=0)
    fees: Mapped[Decimal] = mapped_column(MONEY, default=0)
    total: Mapped[Decimal] = mapped_column(MONEY, default=0)
    balance_after: Mapped[Decimal | None] = mapped_column(MONEY)
    paid_on: Mapped[dt.date | None] = mapped_column(Date)
    paid_amount: Mapped[Decimal | None] = mapped_column(MONEY)
    index_factor: Mapped[Decimal | None] = mapped_column(Numeric(12, 8))
    extra_mode: Mapped[str | None] = mapped_column(String(10))
    installments_reduced: Mapped[int | None] = mapped_column(SmallInteger)

    financing: Mapped[Financing] = relationship(back_populates="entries")


class FgtsHolder(UUIDPkMixin, Base):
    """Pessoa CLT da casa: salário bruto (depósito mensal de 8%) e saldo atual do FGTS."""

    __tablename__ = "fgts_holders"

    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    gross_salary: Mapped[Decimal] = mapped_column(MONEY)
    balance: Mapped[Decimal] = mapped_column(MONEY, default=0, server_default=text("0"))
    balance_date: Mapped[dt.date | None] = mapped_column(Date)
