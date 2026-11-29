import uuid
import datetime as dt
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from app.modules.transactions.schemas import CategoryRef

GoalStatus = Literal["no_goal", "no_income", "on_track", "at_risk", "over"]


class Goal(BaseModel):
    """Meta de economia: % da renda que NÃO deve ser gasta.

    - ``spending_limit`` = ganhos × (1 − meta)
    - ``on_track``: gastou até 85% do limite · ``at_risk``: entre 85% e 100% ·
      ``over``: passou do limite (meta não cumprida).
    """

    pct: Decimal | None
    status: GoalStatus
    savings_rate: Decimal | None  # (ganhos − despesas) ÷ ganhos
    spending_limit: Decimal | None
    remaining: Decimal | None  # quanto ainda dá para gastar sem furar a meta
    used_pct: Decimal | None  # despesas ÷ limite
    # "promised": no mês atual, se o salário ainda não caiu, a meta usa a renda prometida.
    income_basis: Literal["actual", "promised"] = "actual"
    expected_income: Decimal | None = None


class CategorySlice(BaseModel):
    category: CategoryRef | None  # None = sem categoria
    amount: Decimal
    share: Decimal  # fração das despesas do período (0..1)
    count: int


class MonthPoint(BaseModel):
    month: str  # YYYY-MM
    income: Decimal
    expense: Decimal
    net: Decimal
    savings_rate: Decimal | None


class DayPoint(BaseModel):
    date: dt.date
    expense: Decimal
    cumulative: Decimal


class DashboardOut(BaseModel):
    date_from: dt.date
    date_to: dt.date
    income: Decimal
    expense: Decimal
    net: Decimal
    transactions: int
    goal: Goal
    by_category: list[CategorySlice]
    monthly: list[MonthPoint]
    daily: list[DayPoint]


class MemberSpending(BaseModel):
    user_id: uuid.UUID | None
    name: str
    expense: Decimal
    income: Decimal
    share: Decimal  # fatia das despesas (0–1)
