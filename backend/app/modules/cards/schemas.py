import datetime as dt
import uuid
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


class InvoiceOut(BaseModel):
    closing: dt.date
    period_start: dt.date | None
    due: dt.date
    due_estimated: bool  # sem dia de vencimento informado na conta
    total: Decimal
    purchases: int
    installments: Decimal  # quanto da fatura é parcela de compras antigas
    status: Literal["paid", "open", "overdue"]
    paid_on: dt.date | None


class FutureMonth(BaseModel):
    month: str
    amount: Decimal


class CardOut(BaseModel):
    account_id: uuid.UUID
    name: str
    institution: str
    limit: Decimal | None
    due_day: int | None
    invoices: list[InvoiceOut]  # mais recentes primeiro
    open_total: Decimal  # lançado depois do último fechamento (ainda sem extrato)
    open_count: int
    next_closing: dt.date | None
    future: list[FutureMonth]  # parcelas que ainda vão cair, por mês
    future_total: Decimal
    used: Decimal  # faturas não pagas + aberta + parcelas futuras
    available: Decimal | None
    future_share: Decimal | None  # parcelas futuras ÷ limite
