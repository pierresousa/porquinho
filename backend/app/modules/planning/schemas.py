import datetime as dt
import uuid
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

from app.modules.transactions.schemas import CategoryRef

PositiveMoney = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)]
Day = Annotated[int, Field(ge=1, le=31)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


def _first(value: dt.date | None) -> dt.date | None:
    return value.replace(day=1) if value else None


class BillIn(BaseModel):
    description: Description
    amount: PositiveMoney
    day_of_month: Day = 10
    category_id: uuid.UUID | None = None
    start_month: dt.date | None = None  # padrão: mês atual
    end_month: dt.date | None = None

    @field_validator("start_month", "end_month")
    @classmethod
    def _month(cls, value: dt.date | None) -> dt.date | None:
        return _first(value)

    @model_validator(mode="after")
    def _range(self) -> "BillIn":
        if self.start_month and self.end_month and self.end_month < self.start_month:
            raise ValueError("O mês final não pode ser antes do inicial.")
        return self


class BillUpdate(BaseModel):
    description: Description | None = None
    amount: PositiveMoney | None = None
    day_of_month: Day | None = None
    category_id: uuid.UUID | None = None
    start_month: dt.date | None = None
    end_month: dt.date | None = None
    is_active: bool | None = None

    @field_validator("start_month", "end_month")
    @classmethod
    def _month(cls, value: dt.date | None) -> dt.date | None:
        return _first(value)


class BillOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    description: str
    amount: Decimal
    day_of_month: int
    category: CategoryRef | None
    start_month: dt.date
    end_month: dt.date | None
    is_active: bool


class ProjectionMonth(BaseModel):
    month: str  # YYYY-MM
    income: Decimal
    income_source: Literal["promises", "average", "none"]
    bills: Decimal
    installments: Decimal  # parcelas de compras já feitas
    financing: Decimal  # prestações de financiamentos
    variable: Decimal  # gastos do dia a dia (estimativa)
    envelopes: Decimal = Decimal("0")  # quanto guardar nas caixinhas (valor sugerido por mês)
    expense: Decimal  # soma das despesas
    net: Decimal
    cumulative: Decimal
    savings_rate: Decimal | None
    meets_goal: bool | None


class DayToDayOut(BaseModel):
    """Como os gastos do dia a dia foram calculados (médias mensais)."""

    total: Decimal  # todas as despesas
    installments: Decimal  # parcelas de compras (x/y) nos extratos
    bills: Decimal  # contas fixas cadastradas
    financing: Decimal  # prestações dos financiamentos
    day_to_day: Decimal


class ProjectionBaseline(BaseModel):
    average_expense: Decimal  # média dos últimos meses completos, sem parcelas
    average_income: Decimal
    months_used: int
    bills_monthly: Decimal
    financing_monthly: Decimal
    envelopes_monthly: Decimal = Decimal("0")
    variable_estimate: Decimal
    variable_source: Literal["auto", "manual"]
    goal_pct: Decimal | None
    day_to_day: DayToDayOut | None = None


class ProjectionOut(BaseModel):
    baseline: ProjectionBaseline
    months: list[ProjectionMonth]
    total_income: Decimal
    total_expense: Decimal
    total_net: Decimal
    first_negative_month: str | None


class BillSuggestion(BaseModel):
    key: str
    description: str
    amount: Decimal  # último valor
    median: Decimal
    day_of_month: int
    category: CategoryRef | None
    months: int  # em quantos dos últimos 6 meses apareceu
    last_date: dt.date


class DismissIn(BaseModel):
    key: Annotated[str, StringConstraints(min_length=1, max_length=80)]
