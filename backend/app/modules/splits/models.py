import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import JSON, Date, DateTime, ForeignKey, Numeric, SmallInteger, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import TimestampMixin, UUIDPkMixin


class SplitGroup(UUIDPkMixin, TimestampMixin, Base):
    """Grupo de divisão de despesas (como o Splitwise). Pertence ao workspace de quem criou,
    mas os convidados entram SÓ no grupo de divisão — não no workspace."""

    __tablename__ = "split_groups"

    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    name: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(10), default="open", server_default="open")  # open | closed


class SplitParticipant(UUIDPkMixin, Base):
    """Uma "parte" da divisão: uma pessoa ou uma família inteira.

    Família: ``user_id`` é quem lança e recebe pela família (o principal); ``weight`` é o
    número de pessoas que entram na conta; ``members`` guarda quem são (para mostrar).
    """

    __tablename__ = "split_participants"
    __table_args__ = (UniqueConstraint("split_group_id", "user_id", name="uq_split_participants_group_user"),)

    split_group_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("split_groups.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    display_name: Mapped[str] = mapped_column(String(120))
    weight: Mapped[int] = mapped_column(SmallInteger, default=1)
    household_workspace_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("workspaces.id", ondelete="SET NULL")
    )
    members: Mapped[list | None] = mapped_column(JSON)  # [{"user_id": "...", "name": "..."}]
    joined_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SplitExpense(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "split_expenses"

    split_group_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("split_groups.id", ondelete="CASCADE"), index=True)
    paid_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("split_participants.id", ondelete="CASCADE"))
    description: Mapped[str] = mapped_column(String(120))
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    date: Mapped[dt.date] = mapped_column(Date)
    among: Mapped[list] = mapped_column(JSON)  # ids das partes que dividem esta despesa
    # Veio de um lançamento do extrato ("Dividir"): evita lançar duas vezes.
    transaction_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("transactions.id", ondelete="SET NULL"))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class SplitPayment(UUIDPkMixin, TimestampMixin, Base):
    """Acerto: uma parte pagou outra (ex.: Pix para quitar a dívida)."""

    __tablename__ = "split_payments"

    split_group_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("split_groups.id", ondelete="CASCADE"), index=True)
    from_participant: Mapped[uuid.UUID] = mapped_column(ForeignKey("split_participants.id", ondelete="CASCADE"))
    to_participant: Mapped[uuid.UUID] = mapped_column(ForeignKey("split_participants.id", ondelete="CASCADE"))
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    date: Mapped[dt.date] = mapped_column(Date)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class SplitInvite(UUIDPkMixin, Base):
    """Link de convite para o grupo de divisão (vale para várias pessoas até expirar)."""

    __tablename__ = "split_invites"

    split_group_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("split_groups.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    invited_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
