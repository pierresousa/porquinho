import datetime as dt
from decimal import Decimal

from pydantic import BaseModel

from app.modules.transactions.schemas import CategoryRef


class ReportMonth(BaseModel):
    month: str  # YYYY-MM
    income: Decimal
    expense: Decimal
    net: Decimal
    savings_rate: Decimal | None


class CategoryRow(BaseModel):
    category: CategoryRef | None  # None = sem categoria
    total: Decimal
    share: Decimal  # 0..1 do total do tipo (ganhos ou despesas)
    monthly_average: Decimal
    by_month: list[Decimal]  # alinhado com ``months``
    count: int


class MerchantRow(BaseModel):
    name: str
    total: Decimal
    count: int


class TopExpense(BaseModel):
    date: dt.date
    description: str
    amount: Decimal
    category: CategoryRef | None


class PeriodTotals(BaseModel):
    date_from: dt.date
    date_to: dt.date
    income: Decimal
    expense: Decimal
    net: Decimal


class ReportOut(BaseModel):
    date_from: dt.date
    date_to: dt.date
    months: list[ReportMonth]
    income: Decimal
    expense: Decimal
    net: Decimal
    savings_rate: Decimal | None
    monthly_income_avg: Decimal
    monthly_expense_avg: Decimal
    transactions: int
    best_month: str | None  # maior sobra
    worst_month: str | None  # menor sobra
    expense_by_category: list[CategoryRow]
    income_by_category: list[CategoryRow]
    top_merchants: list[MerchantRow]
    top_expenses: list[TopExpense]
    previous: PeriodTotals  # período anterior de mesmo tamanho
