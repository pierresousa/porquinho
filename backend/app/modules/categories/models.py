import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import TimestampMixin, UUIDPkMixin


class Category(UUIDPkMixin, TimestampMixin, Base):
    """Categoria de ganho (``income``) ou despesa (``expense``).

    ``workspace_id`` nulo = categoria padrão do sistema, visível para todos.
    """

    __tablename__ = "categories"
    __table_args__ = (
        Index(
            "uq_categories_workspace_kind_name",
            "workspace_id",
            "kind",
            text("lower(name)"),
            unique=True,
            postgresql_where=text("workspace_id IS NOT NULL"),
        ),
    )

    workspace_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(10))
    name: Mapped[str] = mapped_column(String(60))
    icon: Mapped[str | None] = mapped_column(String(16))
    color: Mapped[str | None] = mapped_column(String(9))
    is_system: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
