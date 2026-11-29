import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import TimestampMixin, UUIDPkMixin


class User(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "users"

    name: Mapped[str] = mapped_column(String(120))
    # Sempre gravado em minúsculas (normalizado no service).
    email: Mapped[str] = mapped_column(String(320), unique=True)
    # Nulo para quem só entra com o Google (pode definir uma senha depois).
    password_hash: Mapped[str | None] = mapped_column(String(255))
    google_sub: Mapped[str | None] = mapped_column(String(64), unique=True)
    # Registro de aceite dos termos/política (LGPD: transparência e prova do aceite).
    terms_version: Mapped[str | None] = mapped_column(String(20))
    terms_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Lembretes por e-mail (extrato novo para importar). A pessoa desliga em Configurações.
    notify_email: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))

    @property
    def has_password(self) -> bool:
        return self.password_hash is not None

    @property
    def needs_terms(self) -> bool:
        from app.core.legal import TERMS_VERSION

        return self.terms_version != TERMS_VERSION


class RefreshToken(UUIDPkMixin, Base):
    """Refresh tokens opacos com rotação.

    ``family_id`` agrupa a cadeia de rotações de um mesmo login: se um token já
    rotacionado for reapresentado (possível roubo), a família inteira é revogada.
    """

    __tablename__ = "refresh_tokens"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    family_id: Mapped[uuid.UUID] = mapped_column(index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    user_agent: Mapped[str | None] = mapped_column(String(255))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class PasswordResetToken(UUIDPkMixin, Base):
    """Link de redefinição de senha: guardamos só o hash; vale 30 minutos e uma única vez."""

    __tablename__ = "password_reset_tokens"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
