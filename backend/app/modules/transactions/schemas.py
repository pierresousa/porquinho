import datetime as dt
import uuid
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

TransactionKind = Literal["income", "expense", "refund", "transfer", "card_payment"]
Description = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
Money = Annotated[Decimal, Field(max_digits=14, decimal_places=2)]
Installment = Annotated[int, Field(ge=1, le=360)]

KINDS_WITHOUT_CATEGORY = {"transfer", "card_payment"}


def check_consistency(
    kind: str,
    amount: Decimal,
    category_id: uuid.UUID | None,
    installment_no: int | None,
    installment_total: int | None,
) -> None:
    """Regras de coerência de um lançamento. Lança ``ValueError`` com mensagem amigável."""
    if amount == 0:
        raise ValueError("O valor não pode ser zero.")
    if kind == "expense" and amount > 0:
        raise ValueError("Despesas devem ter valor negativo.")
    if kind in {"income", "refund"} and amount < 0:
        raise ValueError("Ganhos e estornos devem ter valor positivo.")
    if kind in KINDS_WITHOUT_CATEGORY and category_id is not None:
        raise ValueError("Transferências e pagamentos de fatura não têm categoria.")
    if (installment_no is None) != (installment_total is None):
        raise ValueError("Informe a parcela atual e o total de parcelas.")
    if installment_no is not None and installment_total is not None:
        if installment_no > installment_total:
            raise ValueError("A parcela atual não pode ser maior que o total.")


class TransactionIn(BaseModel):
    account_id: uuid.UUID
    date: dt.date
    description: Description
    amount: Money
    kind: TransactionKind
    category_id: uuid.UUID | None = None
    notes: Notes | None = None
    installment_no: Installment | None = None
    installment_total: Installment | None = None

    @model_validator(mode="after")
    def _consistent(self) -> "TransactionIn":
        check_consistency(
            self.kind, self.amount, self.category_id, self.installment_no, self.installment_total
        )
        return self


class TransactionUpdate(BaseModel):
    """Campos omitidos ficam como estão. ``category_id``/``notes``/parcelas
    aceitam ``null`` explícito para limpar o valor."""

    account_id: uuid.UUID | None = None
    date: dt.date | None = None
    description: Description | None = None
    amount: Money | None = None
    kind: TransactionKind | None = None
    category_id: uuid.UUID | None = None
    notes: Notes | None = None
    installment_no: Installment | None = None
    installment_total: Installment | None = None


class Ref(BaseModel):
    id: uuid.UUID
    name: str


class CategoryRef(BaseModel):
    id: uuid.UUID
    name: str
    icon: str | None
    color: str | None


class TransactionOut(BaseModel):
    id: uuid.UUID
    date: dt.date
    description: str
    amount: Decimal
    kind: TransactionKind
    account: Ref
    category: CategoryRef | None
    notes: str | None
    installment_no: int | None
    installment_total: int | None
    categorization_source: str
    created_by: Ref | None
    created_at: dt.datetime


class Totals(BaseModel):
    """Totais do filtro. Transferências e pagamentos de fatura ficam de fora."""

    income: Decimal
    expense: Decimal
    net: Decimal


class TransactionPage(BaseModel):
    items: list[TransactionOut]
    total: int
    totals: Totals
