"""Sugestões para o Perguntar: perguntas que ele não entendeu (ou respondeu errado).

Só é guardado o que a pessoa escolhe enviar, num botão, e sem ligação com ela: nem usuário,
nem espaço, nem valores. Números e e-mails são apagados do texto antes de salvar. Quem mantém
o Porquinho lê essas frases para ensinar novos jeitos de perguntar.
"""

import re
import uuid
from datetime import datetime

from sqlalchemy import DateTime, String, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.models import UUIDPkMixin

EMAIL = re.compile(r"\S+@\S+")
NUMBER = re.compile(r"\d[\d.,]*")
SPACES = re.compile(r"\s+")


class AskFeedback(UUIDPkMixin, Base):
    __tablename__ = "ask_feedback"

    kind: Mapped[str] = mapped_column(String(20))  # not_understood | wrong_answer
    question: Mapped[str] = mapped_column(String(300))
    interpretation: Mapped[str | None] = mapped_column(String(300))  # como o Porquinho entendeu
    comment: Mapped[str | None] = mapped_column(String(300))  # o que a pessoa esperava
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


def sanitize(text: str | None, limit: int = 300) -> str | None:
    """Tira e-mails e números (valores, datas, contas). "quanto gastei em 12/2025" → "quanto gastei em #/#"."""
    if not text:
        return None
    clean = SPACES.sub(" ", NUMBER.sub("#", EMAIL.sub("[e-mail]", text))).strip()
    return clean[:limit] or None


async def record(session: AsyncSession, kind: str, question: str, interpretation: list[str],
                 comment: str | None) -> None:
    session.add(AskFeedback(
        id=uuid.uuid4(), kind=kind, question=sanitize(question) or "",
        interpretation=sanitize(" | ".join(interpretation)) if interpretation else None,
        comment=sanitize(comment),
    ))
    await session.flush()


async def recent(session: AsyncSession, limit: int = 500) -> list[AskFeedback]:
    return list(await session.scalars(select(AskFeedback).order_by(AskFeedback.created_at.desc()).limit(limit)))
