import datetime as dt
import uuid

from sqlalchemy import Date, DateTime, ForeignKey, String, Text, UniqueConstraint, false, func, true
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import UUIDPkMixin


class PluggyConnection(UUIDPkMixin, Base):
    """Credencial do Meu Pluggy de uma pessoa, dentro de um espaço.

    ``credentials`` guarda Client ID + Client Secret cifrados (ver ``vault.py``); a API nunca
    devolve esse campo. Para a tela, só os 4 últimos caracteres do Client ID.
    """

    __tablename__ = "pluggy_connections"
    __table_args__ = (UniqueConstraint("workspace_id", "user_id", name="uq_pluggy_connection_ws_user"),)

    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    credentials: Mapped[str] = mapped_column(Text)
    client_id_hint: Mapped[str] = mapped_column(String(8))
    # Validade do Client Secret (o painel do Pluggy mostra). Sem a informação, estimamos 180 dias.
    secret_expires_on: Mapped[dt.date | None] = mapped_column(Date)
    secret_expiry_estimated: Mapped[bool] = mapped_column(default=True, server_default=true())
    status: Mapped[str] = mapped_column(String(20), default="ok", server_default="ok")  # ok | expired | invalid | error
    last_error: Mapped[str | None] = mapped_column(String(300))
    last_sync_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    last_sync_day: Mapped[dt.date | None] = mapped_column(Date)  # dia (horário de Brasília) da última sincronização
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PluggyItem(UUIDPkMixin, Base):
    """Uma conexão autorizada no Meu Pluggy (item). Guardamos só o id e o estado."""

    __tablename__ = "pluggy_items"
    __table_args__ = (UniqueConstraint("connection_id", "item_id", name="uq_pluggy_item_connection"),)

    connection_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pluggy_connections.id", ondelete="CASCADE"),
                                                     index=True)
    item_id: Mapped[str] = mapped_column(String(64))
    connector_name: Mapped[str | None] = mapped_column(String(80))
    status: Mapped[str | None] = mapped_column(String(40))
    consent_expires_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PluggyAccount(UUIDPkMixin, Base):
    """Conta vista no Pluggy e a conta do Porquinho que recebe os lançamentos dela.

    Sem ``account_id`` (e sem ``ignored``) a conta espera a pessoa escolher o destino.
    Do número da conta guardamos só os 4 últimos dígitos.
    """

    __tablename__ = "pluggy_accounts"
    __table_args__ = (UniqueConstraint("connection_id", "pluggy_account_id", name="uq_pluggy_account_connection"),)

    connection_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pluggy_connections.id", ondelete="CASCADE"),
                                                     index=True)
    item_id: Mapped[str] = mapped_column(String(64))
    pluggy_account_id: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(120))
    type: Mapped[str] = mapped_column(String(10))  # BANK | CREDIT
    subtype: Mapped[str | None] = mapped_column(String(30))
    number_hint: Mapped[str | None] = mapped_column(String(4))
    account_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("financial_accounts.id", ondelete="SET NULL"))
    ignored: Mapped[bool] = mapped_column(default=False, server_default=false())
    synced_until: Mapped[dt.date | None] = mapped_column(Date)
    last_imported: Mapped[int | None] = mapped_column()
