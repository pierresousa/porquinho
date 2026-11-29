import datetime as dt
import re
import uuid
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator

AssetType = Literal["acao", "fii", "etf", "bdr"]
TICKER_RE = re.compile(r"^[A-Z]{4}\d{1,2}$")


def clean_ticker(value: str) -> str:
    ticker = value.strip().upper().removesuffix(".SA")
    if ticker.endswith("F") and TICKER_RE.match(ticker[:-1]):
        ticker = ticker[:-1]  # mercado fracionário é o mesmo ativo
    if not TICKER_RE.match(ticker):
        raise ValueError("Código inválido. Use o código da B3, ex.: PETR4, BBAS3, HGLG11, IVVB11.")
    return ticker


class TradeIn(BaseModel):
    ticker: str
    asset_type: AssetType
    side: Literal["buy", "sell", "split"]
    date: dt.date
    quantity: Annotated[Decimal, Field(gt=0, max_digits=20, decimal_places=6)]
    price: Annotated[Decimal, Field(ge=0, max_digits=16, decimal_places=6)] = Decimal("0")
    fees: Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)] = Decimal("0")
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None

    @field_validator("ticker")
    @classmethod
    def check_ticker(cls, value: str) -> str:
        return clean_ticker(value)


class IncomeIn(BaseModel):
    ticker: str
    kind: Literal["dividendo", "jcp", "rendimento"]
    date: dt.date
    amount: Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)]
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None

    @field_validator("ticker")
    @classmethod
    def check_ticker(cls, value: str) -> str:
        return clean_ticker(value)


class TradeOut(BaseModel):
    id: uuid.UUID
    ticker: str
    asset_type: AssetType
    side: Literal["buy", "sell", "split"]
    date: dt.date
    quantity: Decimal
    price: Decimal
    fees: Decimal
    total: Decimal
    note: str | None


class IncomeOut(BaseModel):
    id: uuid.UUID
    ticker: str
    kind: Literal["dividendo", "jcp", "rendimento"]
    date: dt.date
    amount: Decimal
    note: str | None


class PositionOut(BaseModel):
    ticker: str
    name: str | None
    asset_type: AssetType
    quantity: Decimal
    average_price: Decimal
    cost: Decimal
    price: Decimal | None
    day_change_pct: Decimal | None
    value: Decimal | None
    result: Decimal | None  # valorização não realizada
    result_pct: Decimal | None
    weight: Decimal | None  # fatia da carteira (0..1)
    incomes_12m: Decimal
    yield_on_cost_12m: Decimal | None


class AllocationOut(BaseModel):
    asset_type: AssetType
    value: Decimal
    weight: Decimal


class TaxMonthOut(BaseModel):
    month: str
    sales_acoes: Decimal
    sales_total: Decimal
    result_acoes: Decimal
    result_comum: Decimal  # BDR + ETF
    result_fii: Decimal
    exempt: bool
    exempt_profit: Decimal
    taxable: Decimal
    tax: Decimal
    irrf: Decimal
    darf: Decimal
    carried: Decimal
    due_date: dt.date | None
    losses_comum: Decimal
    losses_fii: Decimal


class StocksOverview(BaseModel):
    cached_at: dt.datetime | None = None  # último cálculo guardado (None = calculado agora)
    value: Decimal
    cost: Decimal
    result: Decimal
    result_pct: Decimal | None
    realized_year: Decimal
    incomes_12m: Decimal
    incomes_by_year: dict[int, Decimal]
    month_sales_acoes: Decimal  # vendido de ações no mês atual (limite de isenção)
    exemption_left: Decimal
    positions: list[PositionOut]
    allocation: list[AllocationOut]
    tax_months: list[TaxMonthOut]
    trades: list[TradeOut]
    incomes: list[IncomeOut]
    quotes_as_of: dt.datetime | None
    quotes_missing: list[str]
    disclaimer: str


class QuoteOut(BaseModel):
    ticker: str
    name: str | None
    price: Decimal | None
    suggested_type: AssetType


class B3Row(BaseModel):
    date: dt.date
    kind: Literal["buy", "sell", "split", "bonus", "dividendo", "jcp", "rendimento"]
    ticker: str
    quantity: Decimal | None
    price: Decimal | None
    amount: Decimal | None
    duplicate: bool


class B3ImportOut(BaseModel):
    file_kind: Literal["negociacao", "movimentacao"]
    new_trades: int
    new_incomes: int
    duplicates: int
    ignored: dict[str, int]
    rows: list[B3Row]  # até 200, mais recentes primeiro
    error: str | None  # ex.: venda de ação que não estava na carteira
    imported: bool
