import datetime as dt
import uuid
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

AssetKind = Literal["carro", "moto", "apartamento", "casa", "terreno", "outro"]
Money = Annotated[Decimal, Field(ge=0, max_digits=16, decimal_places=2)]


class WealthAssetIn(BaseModel):
    kind: AssetKind
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    value: Money
    purchase_value: Money | None = None
    purchase_date: dt.date | None = None
    financing_id: uuid.UUID | None = None


class WealthAssetOut(WealthAssetIn):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    financing_name: str | None = None
    financing_balance: Decimal | None = None
    financing_paid: Decimal | None = None  # entrada + amortizado


class WealthPart(BaseModel):
    key: Literal["goods", "paid", "cash", "reserve", "stocks", "crypto", "debts"]
    label: str
    value: Decimal
    detail: str | None = None


class WealthPoint(BaseModel):
    month: str
    assets: Decimal
    debts: Decimal
    total: Decimal


class WealthOut(BaseModel):
    cached_at: dt.datetime | None = None  # último cálculo guardado (None = calculado agora)
    parts: list[WealthPart]
    assets: Decimal
    debts: Decimal
    total: Decimal  # bens + investimentos − dívidas
    total_without_debts: Decimal
    change: Decimal | None  # vs. mês anterior registrado
    history: list[WealthPoint]
    goods: list[WealthAssetOut]
    notes: list[str]
    envelopes: Decimal = Decimal("0")  # reservado em caixinhas (já está dentro do dinheiro das contas)


class TaxAsset(BaseModel):
    group: str  # ex.: "03 – Participações societárias"
    code: str | None  # código do programa, quando confiável
    name: str
    discrimination: str  # texto sugerido para a "Discriminação"
    previous: Decimal  # situação em 31/12 do ano anterior
    current: Decimal  # situação em 31/12 do ano


class TaxIncome(BaseModel):
    kind: Literal["dividendo", "rendimento", "jcp"]
    ticker: str
    amount: Decimal


class TaxDebt(BaseModel):
    name: str
    lender: str | None
    previous: Decimal
    current: Decimal
    paid_in_year: Decimal


class TaxMonth(BaseModel):
    month: str
    sales_acoes: Decimal
    result: Decimal
    exempt: bool
    darf: Decimal
    due_date: dt.date | None


class CryptoTaxMonthOut(BaseModel):
    month: str
    operations: int
    sales: Decimal
    gain: Decimal
    exempt: bool
    tax: Decimal
    due_date: dt.date | None
    incomplete: bool


class TaxReportOut(BaseModel):
    year: int
    assets: list[TaxAsset]
    incomes: list[TaxIncome]
    incomes_total: dict[str, Decimal]
    debts: list[TaxDebt]
    stock_months: list[TaxMonth]
    darf_total: Decimal
    exempt_profit_total: Decimal
    crypto_months: list[CryptoTaxMonthOut] = []
    crypto_tax_total: Decimal = Decimal("0")
    notes: list[str]
