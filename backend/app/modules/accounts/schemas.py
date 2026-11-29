import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

AccountType = Literal["checking", "credit_card", "cash"]
Institution = Literal["nubank", "itau", "inter", "other"]
AccountName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class AccountIn(BaseModel):
    name: AccountName
    type: AccountType
    institution: Institution = "other"
    owner_id: uuid.UUID | None = None  # titular; padrão: quem cadastra


class AccountUpdate(BaseModel):
    name: AccountName | None = None
    type: AccountType | None = None
    institution: Institution | None = None
    owner_id: uuid.UUID | None = None


class OwnerRef(BaseModel):
    id: uuid.UUID
    name: str


class AccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    type: AccountType
    institution: Institution
    owner: OwnerRef | None = None
    archived_at: datetime | None
