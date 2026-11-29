from decimal import Decimal

from pydantic import BaseModel


class AskRow(BaseModel):
    label: str
    value: Decimal
    hint: str | None = None


class AskOut(BaseModel):
    understood: bool
    answer: str
    interpretation: list[str] = []  # como a pergunta foi entendida (o que, assunto, período)
    details: list[AskRow] = []
    suggestions: list[str] = []
