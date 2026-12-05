import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import (
    text,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import UUIDPkMixin

QTY = Numeric(38, 18)
PRICE = Numeric(24, 8)


class CryptoWallet(UUIDPkMixin, Base):
    """Endereço público acompanhado (somente leitura; nunca pedimos chave privada)."""

    __tablename__ = "crypto_wallets"
    __table_args__ = (UniqueConstraint("workspace_id", "chain", "address", name="uq_crypto_wallets_address"),)

    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    chain: Mapped[str] = mapped_column(String(20))
    address: Mapped[str] = mapped_column(String(120))  # endereço ou xpub/ypub/zpub
    label: Mapped[str | None] = mapped_column(String(60))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_synced_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    last_sync_error: Mapped[str | None] = mapped_column(String(300))
    sync_cursor: Mapped[str | None] = mapped_column(String(100))  # último bloco (EVM) / txid (BTC)
    reported_native_balance: Mapped[Decimal | None] = mapped_column(QTY)


class CryptoMovement(UUIDPkMixin, Base):
    """Entrada, saída ou taxa de um ativo numa carteira."""

    __tablename__ = "crypto_movements"
    __table_args__ = (
        UniqueConstraint(
            "wallet_id", "tx_hash", "asset", "position", "direction", name="uq_crypto_movements_identity"
        ),
    )

    wallet_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("crypto_wallets.id", ondelete="CASCADE"), index=True)
    tx_hash: Mapped[str] = mapped_column(String(100))
    position: Mapped[int] = mapped_column(Integer)  # ordem dentro da transação
    occurred_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), index=True)
    asset: Mapped[str] = mapped_column(String(30))  # símbolo exibido (BTC, ETH, USDC, …)
    contract: Mapped[str | None] = mapped_column(String(100))  # token ERC-20
    price_symbol: Mapped[str | None] = mapped_column(String(10))  # None = sem cotação
    direction: Mapped[str] = mapped_column(String(5))  # in | out | fee
    quantity: Mapped[Decimal] = mapped_column(QTY)
    counterparty: Mapped[str | None] = mapped_column(String(100))
    price_usd: Mapped[Decimal | None] = mapped_column(PRICE)
    price_brl: Mapped[Decimal | None] = mapped_column(PRICE)
    # Custo real informado pela pessoa (ex.: comprou na corretora e depois sacou): total da entrada.
    cost_brl: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    # Saída que não foi venda (ex.: envio para a própria conta na corretora): fica fora do IR.
    not_sale: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    # Venda: quanto a pessoa recebeu de verdade (R$), no lugar do valor de mercado do dia.
    proceeds_brl: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))


class MarketPrice(Base):
    """Fechamento diário em USD (cache; também usado na análise gráfica)."""

    __tablename__ = "market_prices"

    symbol: Mapped[str] = mapped_column(String(10), primary_key=True)
    day: Mapped[dt.date] = mapped_column(Date, primary_key=True)
    close_usd: Mapped[Decimal] = mapped_column(PRICE)
    high_usd: Mapped[Decimal | None] = mapped_column(PRICE)
    low_usd: Mapped[Decimal | None] = mapped_column(PRICE)
    source: Mapped[str] = mapped_column(String(20))


class FxRate(Base):
    """Dólar PTAX (venda) do Banco Central, por dia útil."""

    __tablename__ = "fx_rates"

    day: Mapped[dt.date] = mapped_column(Date, primary_key=True)
    usd_brl: Mapped[Decimal] = mapped_column(Numeric(12, 6))


class CryptoPeriod(UUIDPkMixin, Base):
    """Período salvo para acompanhar o preço médio das compras (ex.: "Acumulação 2022")."""

    __tablename__ = "crypto_periods"

    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(60))
    date_from: Mapped[dt.date] = mapped_column(Date)
    date_to: Mapped[dt.date | None] = mapped_column(Date)  # None = até hoje (período em andamento)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
