import datetime as dt
from decimal import Decimal
import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.modules.transactions.schemas import (
    Description,
    Installment,
    Money,
    Notes,
    Ref,
    TransactionKind,
)

Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
StatementKind = Literal["checking", "credit_card"]
FileFormat = Literal["csv", "ofx", "pdf", "pluggy"]  # pluggy = sincronização do Open Finance
ItemStatus = Literal["new", "duplicate", "possible_duplicate"]


class ImportItem(BaseModel):
    dedup_hash: Sha256
    date: dt.date
    description: Description
    amount: Money
    kind: TransactionKind
    category_id: uuid.UUID | None = None
    installment_no: Installment | None = None
    installment_total: Installment | None = None
    external_id: Annotated[str, StringConstraints(max_length=100)] | None = None
    notes: Notes | None = None
    # O que o Porquinho sugeriu no preview (para medir acertos e aprender).
    suggested_category_id: uuid.UUID | None = None
    suggestion_source: Annotated[str, StringConstraints(max_length=20)] | None = None


class PreviewItem(ImportItem):
    status: ItemStatus


class PreviewCounts(BaseModel):
    total: int
    new: int
    duplicate: int
    possible_duplicate: int


class ImportPreviewOut(BaseModel):
    account_id: uuid.UUID
    institution: str
    statement_kind: StatementKind
    file_format: FileFormat
    file_sha256: Sha256
    period_start: dt.date | None
    period_end: dt.date | None
    warnings: list[str]
    counts: PreviewCounts
    items: list[PreviewItem]
    balance_date: dt.date | None = None  # saldo que o próprio extrato informa (fim do dia)
    balance_amount: Decimal | None = None


class ImportCommitIn(BaseModel):
    account_id: uuid.UUID
    institution: Annotated[str, StringConstraints(max_length=30)]
    statement_kind: StatementKind
    file_format: FileFormat
    file_sha256: Sha256
    period_start: dt.date | None = None
    period_end: dt.date | None = None
    items: Annotated[list[ImportItem], Field(min_length=1, max_length=5000)]
    balance_date: dt.date | None = None
    balance_amount: Annotated[Decimal, Field(max_digits=14, decimal_places=2)] | None = None


class ImportCommitOut(BaseModel):
    batch_id: uuid.UUID
    imported: int
    skipped: int


class ImportBatchOut(BaseModel):
    id: uuid.UUID
    account: Ref
    institution: str
    file_format: str
    statement_kind: str
    period_start: dt.date | None
    period_end: dt.date | None
    rows_total: int
    rows_imported: int
    rows_skipped: int
    created_by: Ref | None
    created_at: dt.datetime
    reverted_at: dt.datetime | None
