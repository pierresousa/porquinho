import datetime as dt
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


class WealthPart(BaseModel):
    key: Literal["reserve", "stocks", "crypto", "debts"]
    label: str
    value: Decimal
    detail: str | None = None


class WealthPoint(BaseModel):
    month: str
    assets: Decimal
    debts: Decimal
    total: Decimal


class WealthOut(BaseModel):
    parts: list[WealthPart]
    assets: Decimal
    debts: Decimal
    total: Decimal
    change: Decimal | None  # vs. mês anterior registrado
    history: list[WealthPoint]
    notes: list[str]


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


class TaxReportOut(BaseModel):
    year: int
    assets: list[TaxAsset]
    incomes: list[TaxIncome]
    incomes_total: dict[str, Decimal]
    debts: list[TaxDebt]
    stock_months: list[TaxMonth]
    darf_total: Decimal
    exempt_profit_total: Decimal
    notes: list[str]
