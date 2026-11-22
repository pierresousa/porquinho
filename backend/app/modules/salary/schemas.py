import datetime as dt
import uuid
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

from app.modules.transactions.schemas import CategoryRef

PositiveMoney = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)]
Day = Annotated[int, Field(ge=1, le=31)]


def _first_of_month(value: dt.date | None) -> dt.date | None:
    return value.replace(day=1) if value else None


class PromiseIn(BaseModel):
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    amount: PositiveMoney
    day_of_month: Day = 5
    category_id: uuid.UUID | None = None
    start_month: dt.date | None = None  # padrão: mês atual
    end_month: dt.date | None = None

    @field_validator("start_month", "end_month")
    @classmethod
    def _month(cls, value: dt.date | None) -> dt.date | None:
        return _first_of_month(value)

    @model_validator(mode="after")
    def _range(self) -> "PromiseIn":
        if self.start_month and self.end_month and self.end_month < self.start_month:
            raise ValueError("O mês final não pode ser antes do inicial.")
        return self


class PromiseUpdate(BaseModel):
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)] | None = None
    amount: PositiveMoney | None = None
    day_of_month: Day | None = None
    category_id: uuid.UUID | None = None
    start_month: dt.date | None = None
    end_month: dt.date | None = None
    is_active: bool | None = None

    @field_validator("start_month", "end_month")
    @classmethod
    def _month(cls, value: dt.date | None) -> dt.date | None:
        return _first_of_month(value)


class PromiseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    description: str
    amount: Decimal
    day_of_month: int
    category: CategoryRef | None
    start_month: dt.date
    end_month: dt.date | None
    is_active: bool


# ------------------------------------------------------------- simulador


class SimulationIn(BaseModel):
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = "Compra"
    total_amount: PositiveMoney
    mode: Literal["cash", "installments"]
    installments: Annotated[int, Field(ge=1, le=48)] = 1
    monthly_interest_pct: Annotated[Decimal, Field(ge=0, le=20, max_digits=5, decimal_places=3)] = Decimal("0")
    first_due_month: dt.date | None = None  # padrão: mês atual (à vista) ou próximo (parcelado)
    current_balance: Annotated[Decimal, Field(max_digits=14, decimal_places=2)] = Decimal("0")
    horizon_months: Annotated[int, Field(ge=6, le=36)] = 12

    @field_validator("first_due_month")
    @classmethod
    def _month(cls, value: dt.date | None) -> dt.date | None:
        return _first_of_month(value)

    @model_validator(mode="after")
    def _mode(self) -> "SimulationIn":
        if self.mode == "installments" and self.installments < 2:
            raise ValueError("Compra parcelada precisa de pelo menos 2 parcelas.")
        if self.mode == "cash":
            self.installments = 1
        return self


class Baseline(BaseModel):
    average_expense: Decimal  # média mensal sem parcelas (últimos meses completos)
    months_used: int
    promised_income_now: Decimal
    committed_next_month: Decimal  # parcelas já assumidas no próximo mês
    goal_pct: Decimal | None


class MonthProjection(BaseModel):
    month: str  # YYYY-MM
    income: Decimal
    baseline_expense: Decimal
    committed: Decimal  # parcelas que já existiam
    purchase: Decimal  # parcela/valor desta compra
    free: Decimal  # sobra do mês = renda − gastos − parcelas − compra
    savings_rate: Decimal | None
    meets_goal: bool | None
    balance: Decimal | None  # saldo acumulado (modo à vista)


class SimulationOut(BaseModel):
    description: str
    mode: Literal["cash", "installments"]
    total_amount: Decimal
    installments: int
    installment_value: Decimal
    total_paid: Decimal
    interest_paid: Decimal
    baseline: Baseline
    months: list[MonthProjection]
    verdict: Literal["comfortable", "tight", "risky", "no_income"]
    verdict_text: str
    months_below_goal: int
    months_negative: int
    min_free: Decimal
    first_negative_month: str | None
    balance_after_purchase: Decimal | None
