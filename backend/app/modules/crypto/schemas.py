import datetime as dt
import uuid
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, StringConstraints


class ChainOut(BaseModel):
    key: str
    name: str
    native_symbol: str
    available: bool
    note: str | None


class WalletIn(BaseModel):
    chain: Annotated[str, StringConstraints(max_length=20)]
    address: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=100)]
    label: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None


class WalletUpdate(BaseModel):
    label: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None


class WalletBalance(BaseModel):
    asset: str
    quantity: Decimal
    value_brl: Decimal | None
    priced: bool


class WalletOut(BaseModel):
    id: uuid.UUID
    chain: str
    chain_name: str
    address: str
    label: str | None
    explorer_url: str
    last_synced_at: dt.datetime | None
    last_sync_error: str | None
    balances: list[WalletBalance]
    value_brl: Decimal | None
    reported_native_balance: Decimal | None
    native_mismatch: bool  # saldo calculado ≠ saldo na rede (histórico incompleto)


class AssetPosition(BaseModel):
    asset: str
    price_symbol: str | None
    quantity: Decimal
    average_cost_usd: Decimal | None
    average_cost_brl: Decimal | None
    cost_basis_brl: Decimal | None
    price_usd: Decimal | None
    price_brl: Decimal | None
    value_brl: Decimal | None
    pnl_brl: Decimal | None
    pnl_pct: Decimal | None
    cost_complete: bool  # todas as entradas tinham cotação histórica


class PortfolioOut(BaseModel):
    assets: list[AssetPosition]
    other_tokens: int  # tokens sem cotação (ex.: airdrops), escondidos dos totais
    wallets: list[WalletOut]
    value_brl: Decimal
    cost_brl: Decimal
    pnl_brl: Decimal
    prices_available: bool


class SyncOut(BaseModel):
    ok: bool
    new_movements: int
    error: str | None
