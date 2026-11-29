import datetime as dt
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


class DueEvent(BaseModel):
    key: str
    date: dt.date
    kind: Literal["bill", "card", "financing", "darf"]
    title: str
    amount: Decimal
    status: Literal["paid", "due", "past"]  # past = data já passou sem pagamento identificado
    estimated: bool = False
    note: str | None = None
    url: str


class CalendarOut(BaseModel):
    month: str
    events: list[DueEvent]
    total_due: Decimal  # ainda a pagar no mês
