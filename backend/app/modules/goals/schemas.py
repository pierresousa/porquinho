import datetime as dt
import uuid
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

Money = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class GoalIn(BaseModel):
    name: Name
    icon: Annotated[str, StringConstraints(max_length=16)] | None = None
    target_amount: Money
    target_date: dt.date
    saved_amount: Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)] = Decimal("0")
    in_reserve: bool = False


class GoalUpdate(BaseModel):
    name: Name | None = None
    icon: Annotated[str, StringConstraints(max_length=16)] | None = None
    target_amount: Money | None = None
    target_date: dt.date | None = None
    saved_amount: Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)] | None = None
    in_reserve: bool | None = None


class DepositIn(BaseModel):
    amount: Annotated[Decimal, Field(max_digits=14, decimal_places=2)]  # negativo = retirada


class GoalOut(BaseModel):
    id: uuid.UUID
    name: str
    icon: str | None
    target_amount: Decimal
    target_date: dt.date
    saved_amount: Decimal  # total guardado (fora da reserva + na reserva)
    in_reserve: bool
    reserve_amount: Decimal  # parte que está na reserva
    remaining: Decimal
    progress: Decimal  # 0–1
    months_left: int
    monthly_needed: Decimal
    status: Literal["achieved", "on_track", "late", "overdue"]
    achieved_at: dt.datetime | None


class GoalsOut(BaseModel):
    goals: list[GoalOut]
    monthly_needed: Decimal  # soma dos objetivos em andamento
    projected_surplus: Decimal | None  # sobra média por mês na projeção (até o prazo mais distante, máx. 12)
    fits: Literal["yes", "tight", "no"] | None
    text: str
