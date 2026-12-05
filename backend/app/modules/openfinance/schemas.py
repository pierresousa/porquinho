import datetime as dt
import uuid
from typing import Annotated

from pydantic import BaseModel, StringConstraints

from app.modules.transactions.schemas import Ref

ClientId = Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=100,
                                            pattern=r"^[A-Za-z0-9_-]+$")]
ClientSecret = Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=200,
                                                pattern=r"^[A-Za-z0-9_-]+$")]
ItemId = Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=64,
                                          pattern=r"^[A-Za-z0-9-]+$")]


class CredentialsIn(BaseModel):
    client_id: ClientId
    client_secret: ClientSecret
    secret_expires_on: dt.date | None = None  # "Válido até" do painel do Pluggy


class SecretExpiryIn(BaseModel):
    secret_expires_on: dt.date


class OpenFinanceNotice(BaseModel):
    """Aviso de algo que vai parar (ou parou) de funcionar."""

    key: str  # estável, para não repetir notificação
    level: str  # soon | expired
    text: str
    due: dt.date | None


class ItemIn(BaseModel):
    item_id: ItemId


class AccountLinkIn(BaseModel):
    """Destino dos lançamentos de uma conta do Pluggy: uma conta existente, uma nova ou nenhuma."""

    account_id: uuid.UUID | None = None
    create: bool = False
    ignored: bool = False


class ConnectTokenOut(BaseModel):
    access_token: str


class ItemOut(BaseModel):
    item_id: str
    connector_name: str | None
    status: str | None
    consent_expires_at: dt.datetime | None


class PluggyAccountOut(BaseModel):
    id: uuid.UUID
    item_id: str
    name: str
    type: str  # checking | credit_card
    number_hint: str | None
    account: Ref | None
    ignored: bool
    suggested_account_id: uuid.UUID | None
    synced_until: dt.date | None
    last_imported: int | None


class ConnectionOut(BaseModel):
    client_id_hint: str
    secret_expires_on: dt.date | None = None
    secret_expiry_estimated: bool = True
    status: str
    last_error: str | None
    last_sync_at: dt.datetime | None
    synced_today: bool
    items: list[ItemOut]
    accounts: list[PluggyAccountOut]
    notices: list[OpenFinanceNotice] = []


class OpenFinanceOut(BaseModel):
    available: bool  # o servidor tem a chave de criptografia configurada
    connection: ConnectionOut | None


class SyncAccountOut(BaseModel):
    name: str
    imported: int


class SyncOut(BaseModel):
    ran: bool
    message: str
    imported: int = 0
    accounts: list[SyncAccountOut] = []
    pending_accounts: int = 0
