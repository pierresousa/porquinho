import datetime as dt
import uuid
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Money = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)]


class EnvelopeIn(BaseModel):
    name: Name
    icon: Annotated[str, StringConstraints(max_length=16)] | None = None
    target_amount: Money | None = None
    monthly_amount: Money | None = None
    category_ids: list[uuid.UUID] = []
    start_date: dt.date | None = None  # padrão: 1º dia do mês atual
    target_date: dt.date | None = None  # chegar no alvo até esta data (precisa de alvo)


class EnvelopeUpdate(BaseModel):
    name: Name | None = None
    icon: Annotated[str, StringConstraints(max_length=16)] | None = None
    target_amount: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)  # 0 = sem alvo
    monthly_amount: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)  # 0 = sem sugestão
    category_ids: list[uuid.UUID] | None = None
    start_date: dt.date | None = None
    target_date: dt.date | None = None  # enviar null tira a data


class MoveIn(BaseModel):
    amount: Money
    date: dt.date | None = None
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None


class TxEnvelopeIn(BaseModel):
    envelope_id: uuid.UUID | None  # None = este gasto não sai de caixinha
    auto: bool = False  # True = volta para a regra automática (pela categoria)


class EnvelopeCategoryOut(BaseModel):
    id: uuid.UUID
    name: str
    icon: str | None


class EnvelopeMoveOut(BaseModel):
    id: uuid.UUID
    date: dt.date
    kind: str  # deposit | withdraw | spend
    description: str
    amount: Decimal  # efeito no saldo da caixinha (+ guardou, − gastou/retirou)
    note: str | None = None  # observação do "guardei"/"retirei"


class EnvelopeOut(BaseModel):
    id: uuid.UUID
    name: str
    icon: str | None
    target_amount: Decimal | None
    monthly_amount: Decimal | None
    start_date: dt.date
    categories: list[EnvelopeCategoryOut]
    balance: Decimal  # pode ficar negativo
    progress: Decimal | None  # saldo ÷ alvo
    deposited_this_month: Decimal
    spent_this_month: Decimal
    missing_this_month: Decimal  # quanto falta guardar no mês para a sugestão
    recent: list[EnvelopeMoveOut]
    target_date: dt.date | None = None
    months_left: int | None = None  # meses até a data, contando o atual
    needed_per_month: Decimal | None = None  # quanto guardar por mês para chegar no alvo na data
    on_track: bool | None = None  # a sugestão mensal dá conta? (None = sem sugestão ou sem data)


class EnvelopesOut(BaseModel):
    envelopes: list[EnvelopeOut]
    total_balance: Decimal
    missing_this_month: Decimal
