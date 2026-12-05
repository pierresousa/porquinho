import datetime as dt
import uuid
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

# fund = gasto pago por uma caixinha: sai dela, não entra nos totais do mês.
TransactionKind = Literal["income", "expense", "refund", "transfer", "card_payment", "fund", "investment"]
# Investimento (fora dos totais, como transferência): aplicação (saída), resgate (entrada) ou rebalanceamento.
InvestmentAction = Literal["application", "redemption", "rebalance"]
Description = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
Money = Annotated[Decimal, Field(max_digits=14, decimal_places=2)]
Installment = Annotated[int, Field(ge=1, le=360)]

KINDS_WITHOUT_CATEGORY = {"transfer", "card_payment", "investment"}
MAX_TAGS = 10


def clean_tags(tags: list[str] | None) -> list[str] | None:
    if tags is None:
        return None
    out: list[str] = []
    for raw in tags:
        tag = " ".join(str(raw).split())[:40]
        if tag and tag.lower() not in {t.lower() for t in out}:
            out.append(tag)
    if len(out) > MAX_TAGS:
        raise ValueError(f"Use no máximo {MAX_TAGS} etiquetas por lançamento.")
    return out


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
    if kind in {"expense", "fund"} and amount > 0:
        raise ValueError("Despesas devem ter valor negativo.")
    if kind in {"income", "refund"} and amount < 0:
        raise ValueError("Ganhos e estornos devem ter valor positivo.")
    if kind in KINDS_WITHOUT_CATEGORY and category_id is not None:
        raise ValueError("Transferências, investimentos e pagamentos de fatura não têm categoria.")
    if (installment_no is None) != (installment_total is None):
        raise ValueError("Informe a parcela atual e o total de parcelas.")
    if installment_no is not None and installment_total is not None:
        if installment_no > installment_total:
            raise ValueError("A parcela atual não pode ser maior que o total.")


def investment_action(kind: str, amount: Decimal, action: str | None) -> str | None:
    """Aplicação é saída e resgate é entrada; rebalanceamento vale nos dois sentidos.

    Sem escolha (ou com uma que não combina com o sinal), deduz pelo sinal do valor.
    """
    if kind != "investment":
        return None
    if action == "rebalance":
        return action
    if action == "application" and amount < 0 or action == "redemption" and amount > 0:
        return action
    return "application" if amount < 0 else "redemption"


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
    tags: list[str] = []
    investment_action: InvestmentAction | None = None  # só para kind "investment"; padrão pelo sinal

    @model_validator(mode="after")
    def _consistent(self) -> "TransactionIn":
        self.tags = clean_tags(self.tags) or []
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
    tags: list[str] | None = None
    investment_action: InvestmentAction | None = None

    @model_validator(mode="after")
    def _tags(self) -> "TransactionUpdate":
        if self.tags is not None:
            self.tags = clean_tags(self.tags)
        return self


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
    investment_action: InvestmentAction | None = None
    account: Ref
    category: CategoryRef | None
    notes: str | None
    installment_no: int | None
    installment_total: int | None
    categorization_source: str
    created_by: Ref | None
    created_at: dt.datetime
    tags: list[str] = []
    split_parent_id: uuid.UUID | None = None
    envelope: Ref | None = None  # caixinha (depósito, retirada ou gasto pago por ela)
    envelope_locked: bool = False
    envelope_move: bool = False  # depósito/retirada da caixinha (conta virtual), não um gasto


class Totals(BaseModel):
    """Totais do filtro. Transferências e pagamentos de fatura ficam de fora."""

    income: Decimal
    expense: Decimal
    net: Decimal


class TransactionPage(BaseModel):
    items: list[TransactionOut]
    total: int
    totals: Totals


class SplitPartIn(BaseModel):
    category_id: uuid.UUID | None = None
    amount: Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)]  # sempre positivo


class SplitIn(BaseModel):
    """Partes do lançamento; a soma tem que bater com o valor total. Uma parte só = desfazer a divisão."""

    parts: Annotated[list[SplitPartIn], Field(min_length=1, max_length=10)]


class SplitPartOut(BaseModel):
    id: uuid.UUID
    category: CategoryRef | None
    amount: Decimal


class SplitOut(BaseModel):
    parent_id: uuid.UUID
    total: Decimal
    parts: list[SplitPartOut]


class TagSummary(BaseModel):
    tag: str
    count: int
    expense: Decimal
    income: Decimal
    first_date: dt.date
    last_date: dt.date
