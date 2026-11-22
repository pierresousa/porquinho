import datetime as dt
import uuid
from typing import Literal

from pydantic import BaseModel

from app.modules.transactions.schemas import CategoryRef


class SuggestionOut(BaseModel):
    category_id: uuid.UUID | None
    source: str | None
    confidence: float | None


class RuleOut(BaseModel):
    id: uuid.UUID
    match_type: Literal["exact", "contains"]
    category_kind: Literal["income", "expense"]
    pattern: str
    category: CategoryRef
    confirmations: int
    corrections: int
    hits: int
    confidence: float
    last_used_at: dt.datetime | None


class StatsOut(BaseModel):
    rules: int
    confirmed: int
    corrected: int
    learned: int
    accuracy: float | None
    uncategorized: int
    days: int


class ApplyOut(BaseModel):
    updated: int
