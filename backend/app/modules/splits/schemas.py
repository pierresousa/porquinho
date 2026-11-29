import datetime as dt
import uuid
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Money = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)]


class SplitIn(BaseModel):
    name: Name
    # Num workspace de família: quem da família entra na divisão (o criador entra sempre).
    member_ids: list[uuid.UUID] | None = None


class SplitUpdate(BaseModel):
    name: Name | None = None
    status: Literal["open", "closed"] | None = None


class HouseholdIn(BaseModel):
    """Entrar (ou atualizar a parte): sozinho ou como família, com acompanhantes.

    - workspace_id/member_ids: grupo de família do Porquinho e quem dele participa.
    - companions: pessoas sem conta que você representa (esposa, filho…); cada uma conta na divisão.
    """

    workspace_id: uuid.UUID | None = None
    member_ids: list[uuid.UUID] | None = None
    companions: Annotated[list[Name], Field(max_length=29)] = []


class ExpenseIn(BaseModel):
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    amount: Money
    date: dt.date | None = None
    paid_by: uuid.UUID | None = None  # padrão: a parte de quem lança
    # None (ou todas as partes) = "todos", inclusive quem entrar depois.
    among: list[uuid.UUID] | None = None
    transaction_id: uuid.UUID | None = None  # lançamento do extrato que originou a despesa


class PaymentIn(BaseModel):
    from_participant: uuid.UUID
    to_participant: uuid.UUID
    amount: Money
    date: dt.date | None = None


class MemberOut(BaseModel):
    user_id: uuid.UUID | None
    name: str


class ParticipantOut(BaseModel):
    id: uuid.UUID
    name: str
    user_id: uuid.UUID | None
    weight: int
    household: bool
    household_workspace_id: uuid.UUID | None = None
    members: list[MemberOut]
    is_me: bool
    paid: Decimal  # total que essa parte pagou de despesas
    share: Decimal  # quanto das despesas cabe a ela
    net: Decimal  # positivo = tem a receber; negativo = deve


class ExpenseOut(BaseModel):
    id: uuid.UUID
    description: str
    amount: Decimal
    date: dt.date
    paid_by: uuid.UUID
    paid_by_name: str
    among: list[uuid.UUID]
    split_all: bool  # dividida entre todos (inclusive quem entra depois)
    transaction_id: uuid.UUID | None = None
    shares: dict[uuid.UUID, Decimal]
    created_by_name: str | None
    can_delete: bool


class PaymentOut(BaseModel):
    id: uuid.UUID
    from_participant: uuid.UUID
    from_name: str
    to_participant: uuid.UUID
    to_name: str
    amount: Decimal
    date: dt.date
    can_delete: bool


class SettlementOut(BaseModel):
    from_participant: uuid.UUID
    from_name: str
    to_participant: uuid.UUID
    to_name: str
    amount: Decimal


class SplitSummary(BaseModel):
    id: uuid.UUID
    name: str
    status: Literal["open", "closed"]
    workspace_name: str
    people: int
    parties: int
    total_spent: Decimal
    my_net: Decimal | None
    updated_at: dt.datetime


class SplitDetail(SplitSummary):
    is_owner: bool
    my_participant_id: uuid.UUID | None
    created_by_name: str | None
    per_person: Decimal | None
    participants: list[ParticipantOut]
    expenses: list[ExpenseOut]
    payments: list[PaymentOut]
    settlements: list[SettlementOut]


class InviteOut(BaseModel):
    token: str
    url: str
    expires_at: dt.datetime


class InvitePublicOut(BaseModel):
    split_name: str
    invited_by: str | None
    people: int
    status: Literal["valid", "expired", "revoked", "closed"]


class JoinOptionOut(BaseModel):
    """Grupos (família) do usuário pelos quais ele pode entrar na divisão."""

    workspace_id: uuid.UUID
    name: str
    members: list[MemberOut]
