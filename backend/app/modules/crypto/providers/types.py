import datetime as dt
from dataclasses import dataclass
from decimal import Decimal


@dataclass
class RawMovement:
    tx_hash: str
    position: int
    occurred_at: dt.datetime
    asset: str
    contract: str | None
    price_symbol: str | None
    direction: str  # in | out | fee
    quantity: Decimal
    counterparty: str | None


@dataclass
class FetchResult:
    movements: list[RawMovement]
    cursor: str | None
    native_balance: Decimal | None
    source: str


def units(raw: int | str, decimals: int) -> Decimal:
    return Decimal(int(raw)) / (Decimal(10) ** decimals)
