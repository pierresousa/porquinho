import datetime as dt
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

# envelope = conta virtual "Caixinhas" (criada pelo sistema, não aparece na lista de contas).
AccountType = Literal["checking", "credit_card", "cash", "envelope"]
UserAccountType = Literal["checking", "credit_card", "cash"]  # o que a pessoa pode criar
Institution = Literal["nubank", "itau", "inter", "bradesco", "bb", "santander", "c6", "sicoob", "caixa", "other"]
AccountName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class AccountIn(BaseModel):
    name: AccountName
    type: UserAccountType
    institution: Institution = "other"
    owner_id: uuid.UUID | None = None  # titular; padrão: quem cadastra


class AccountUpdate(BaseModel):
    name: AccountName | None = None
    type: UserAccountType | None = None
    institution: Institution | None = None
    owner_id: uuid.UUID | None = None
    card_limit: Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)] | None = None
    card_due_day: Annotated[int, Field(ge=1, le=31)] | None = None


class OwnerRef(BaseModel):
    id: uuid.UUID
    name: str


class WorkspaceRef(BaseModel):
    id: uuid.UUID
    name: str


class SharesIn(BaseModel):
    workspace_ids: list[uuid.UUID] = Field(default_factory=list, max_length=20)


class AccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    type: AccountType
    institution: Institution
    owner: OwnerRef | None = None
    card_limit: Decimal | None = None
    card_due_day: int | None = None
    archived_at: datetime | None
    home: WorkspaceRef | None = None  # mora em outro espaço e aparece aqui
    shared_in: list[WorkspaceRef] = []  # grupos onde a conta também aparece


class BalanceIn(BaseModel):
    date: dt.date
    amount: Annotated[Decimal, Field(max_digits=14, decimal_places=2)]  # pode ser negativo (cheque especial)


class SnapshotOut(BaseModel):
    id: uuid.UUID
    date: dt.date
    amount: Decimal
    source: Literal["manual", "statement", "pluggy"]


class GapOut(BaseModel):
    date_from: dt.date
    date_to: dt.date
    expected: Decimal
    reported: Decimal
    diff: Decimal
    text: str


class AccountBalanceOut(BaseModel):
    account_id: uuid.UUID
    account_name: str
    estimate: Decimal | None  # saldo estimado em ``as_of``
    as_of: dt.date | None
    snapshots: list[SnapshotOut]
    gaps: list[GapOut]
