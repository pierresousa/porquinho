import datetime as dt
import uuid
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field


class AskRow(BaseModel):
    label: str
    value: Decimal
    hint: str | None = None


class FeedbackIn(BaseModel):
    kind: Literal["not_understood", "wrong_answer"]
    question: str = Field(min_length=1, max_length=300)
    interpretation: list[Annotated[str, Field(max_length=120)]] = Field(default_factory=list, max_length=8)
    comment: str | None = Field(default=None, max_length=300)


class FeedbackOut(BaseModel):
    id: uuid.UUID
    kind: str
    question: str
    interpretation: str | None
    comment: str | None
    created_at: dt.datetime


class AskOut(BaseModel):
    understood: bool
    answer: str
    interpretation: list[str] = []  # como a pergunta foi entendida (o que, assunto, período)
    details: list[AskRow] = []
    suggestions: list[str] = []
