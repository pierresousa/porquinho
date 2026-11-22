import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import TimestampMixin, UUIDPkMixin


class StockTrade(UUIDPkMixin, TimestampMixin, Base):
    """Compra, venda ou evento (desdobramento/grupamento) de um ativo da B3."""

    __tablename__ = "stock_trades"

    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    ticker: Mapped[str] = mapped_column(String(12), index=True)
    asset_type: Mapped[str] = mapped_column(String(6))  # acao | fii | etf | bdr
    side: Mapped[str] = mapped_column(String(6))  # buy | sell | split
    date: Mapped[dt.date] = mapped_column(Date)
    quantity: Mapped[Decimal] = mapped_column(Numeric(20, 6))  # em "split": fator (2 = cada ação vira 2)
    price: Mapped[Decimal] = mapped_column(Numeric(16, 6), default=0)
    fees: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)  # corretagem + emolumentos
    note: Mapped[str | None] = mapped_column(String(200))


class StockIncome(UUIDPkMixin, TimestampMixin, Base):
    """Provento recebido (dividendo, JCP, rendimento de FII) — valor líquido creditado."""

    __tablename__ = "stock_incomes"

    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    ticker: Mapped[str] = mapped_column(String(12))
    kind: Mapped[str] = mapped_column(String(12))  # dividendo | jcp | rendimento
    date: Mapped[dt.date] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    note: Mapped[str | None] = mapped_column(String(200))


class StockQuote(Base):
    """Cache de cotações (evita consultar a fonte a cada tela)."""

    __tablename__ = "stock_quotes"

    ticker: Mapped[str] = mapped_column(String(12), primary_key=True)
    name: Mapped[str | None] = mapped_column(String(120))
    price: Mapped[Decimal] = mapped_column(Numeric(16, 6))
    previous_close: Mapped[Decimal | None] = mapped_column(Numeric(16, 6))
    source: Mapped[str] = mapped_column(String(20))
    fetched_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
