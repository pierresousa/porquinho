import enum
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Numeric, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import TimestampMixin, UUIDPkMixin


class WorkspaceType(enum.StrEnum):
    personal = "personal"
    group = "group"


class MemberRole(enum.StrEnum):
    owner = "owner"
    admin = "admin"
    member = "member"


class Workspace(UUIDPkMixin, TimestampMixin, Base):
    """Contexto financeiro. Todo dado financeiro pertence a um workspace.

    Cada usuário tem exatamente um workspace ``personal`` (criado no cadastro);
    grupos (ex.: "Família") são workspaces ``group`` com vários membros.
    """

    __tablename__ = "workspaces"
    __table_args__ = (
        Index(
            "uq_workspaces_one_personal_per_owner",
            "owner_id",
            unique=True,
            postgresql_where=text("type = 'personal'"),
        ),
    )

    name: Mapped[str] = mapped_column(String(120))
    type: Mapped[WorkspaceType] = mapped_column(Enum(WorkspaceType, name="workspace_type"))
    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    # Meta de economia mensal (% da renda que NÃO deve ser gasta). Usada na Fase 5.
    savings_goal_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    currency: Mapped[str] = mapped_column(String(3), default="BRL", server_default="BRL")


class WorkspaceMember(Base):
    __tablename__ = "workspace_members"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    role: Mapped[MemberRole] = mapped_column(Enum(MemberRole, name="member_role"))
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
