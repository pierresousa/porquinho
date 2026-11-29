import datetime as dt
import uuid

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import UUIDPkMixin


class NotificationLog(UUIDPkMixin, Base):
    """Avisos já enviados por e-mail (um por pessoa e por assunto), para não repetir."""

    __tablename__ = "notification_log"
    __table_args__ = (UniqueConstraint("user_id", "key", name="uq_notification_log_user_key"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    key: Mapped[str] = mapped_column(String(120))
    sent_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
