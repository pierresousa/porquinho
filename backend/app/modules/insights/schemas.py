import datetime as dt
import uuid
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.modules.transactions.schemas import CategoryRef

Money = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)]


class BudgetIn(BaseModel):
    amount: Money


class BudgetOut(BaseModel):
    category: CategoryRef
    amount: Decimal
    spent: Decimal
    remaining: Decimal
    pct: Decimal  # 0–1+ do limite usado
    status: Literal["ok", "warning", "over"]  # warning a partir de 80%
    projected: Decimal | None  # mês corrente: no ritmo atual, quanto fecha
    average: Decimal  # média dos 3 meses anteriores


class BudgetSuggestion(BaseModel):
    category: CategoryRef
    average: Decimal
    suggested: Decimal


class BudgetsOut(BaseModel):
    month: str
    current: bool
    day: int | None
    days_in_month: int
    total_budget: Decimal
    total_spent: Decimal
    budgets: list[BudgetOut]
    suggestions: list[BudgetSuggestion]


class Anomaly(BaseModel):
    category: CategoryRef
    spent: Decimal  # no mês até hoje
    average: Decimal  # média mensal dos meses anteriores
    projected: Decimal
    kind: Literal["above", "pace"]  # já passou da média | no ritmo de passar
    text: str


class CategoryChange(BaseModel):
    category: CategoryRef | None
    amount: Decimal
    average: Decimal
    diff: Decimal


class BigExpense(BaseModel):
    id: uuid.UUID
    date: dt.date
    description: str
    amount: Decimal
    category: CategoryRef | None


class MonthCloseOut(BaseModel):
    month: str
    income: Decimal
    expense: Decimal
    net: Decimal
    savings_rate: Decimal | None
    goal_pct: Decimal | None
    met_goal: bool | None
    previous_expense: Decimal | None
    transactions: int
    increases: list[CategoryChange]
    decreases: list[CategoryChange]
    biggest: list[BigExpense]
    budgets_kept: int
    budgets_over: list[BudgetOut]
    headline: str


class ReviewTx(BaseModel):
    id: uuid.UUID
    date: dt.date
    description: str
    amount: Decimal
    kind: str
    account: str
    imported: bool


class DuplicatePair(BaseModel):
    key: str
    a: ReviewTx
    b: ReviewTx


class ReviewBill(BaseModel):
    key: str
    description: str
    amount: Decimal
    day_of_month: int


class ReviewStatement(BaseModel):
    account_id: uuid.UUID
    account_name: str
    text: str


class ReviewEnvelope(BaseModel):
    id: uuid.UUID
    name: str
    missing: Decimal


class ReviewOut(BaseModel):
    month: str
    uncategorized_count: int
    uncategorized: list[ReviewTx]
    duplicates: list[DuplicatePair]
    bill_suggestions: list[ReviewBill]
    bill_suggestions_count: int
    statements: list[ReviewStatement]
    previous_month: str
    previous_headline: str | None
    open_items: int  # quantos dos blocos ainda têm pendência
    envelopes: list[ReviewEnvelope] = []  # caixinhas com valor sugerido ainda não guardado no mês
    open_finance: list[str] = []  # avisos: credencial ou autorização do banco vencendo/vencida


class DismissDuplicateIn(BaseModel):
    key: str
