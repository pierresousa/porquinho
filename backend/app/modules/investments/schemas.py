import datetime as dt
import uuid
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints


class ReserveSettingsIn(BaseModel):
    target_months: Annotated[int, Field(ge=1, le=36)] = 6
    target_amount_override: Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)] | None = None


class MovementIn(BaseModel):
    kind: Literal["deposit", "withdraw"]
    amount: Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)]
    date: dt.date | None = None  # padrão: hoje
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None


class MovementOut(BaseModel):
    id: uuid.UUID
    date: dt.date
    amount: Decimal
    note: str | None
    created_by: str | None


class BalancePoint(BaseModel):
    month: str  # YYYY-MM
    balance: Decimal


class ReserveOut(BaseModel):
    target_months: int
    target_amount_override: Decimal | None
    monthly_expense: Decimal  # média dos últimos meses completos (com parcelas)
    expense_months_used: int
    target_amount: Decimal | None  # None = ainda sem base para calcular
    balance: Decimal
    progress: Decimal | None  # 0..1+
    months_covered: Decimal | None  # saldo ÷ gasto mensal
    remaining: Decimal | None
    status: Literal["no_target", "building", "reached"]
    movements: list[MovementOut]
    history: list[BalancePoint]


class StocksOut(BaseModel):
    status: Literal["coming_soon"] = "coming_soon"
    message: str
    positions: list[dict] = []
