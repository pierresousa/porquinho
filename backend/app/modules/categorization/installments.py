"""Compras parceladas: cada parcela segue a categoria das parcelas anteriores da mesma compra.

Uma "série" é: mesma conta, mesmo estabelecimento (sem o texto da parcela), mesmo total de parcelas
e mesmo valor (com folga de centavos, porque a 1ª parcela às vezes tem arredondamento).
"""

import datetime as dt
import re
import uuid
from collections.abc import Iterable, Sequence
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.categorization.normalizer import merchant_key
from app.modules.imports.parsing.text import normalize
from app.modules.transactions.models import Transaction

SOURCE = "installment"
CATEGORIZED_KINDS = ("expense", "refund")
_PARCEL_WORD = re.compile(r"\b(parcelas?|parc|prc|pc)\b")
_PARCEL_NUMBERS = re.compile(r"\b\d{1,3}(?: de)? \d{1,3}\b")


def series_key(description: str) -> str:
    """Estabelecimento sem "PARC 02/10", "Parcela 2/10", "03/12" etc."""
    text = _PARCEL_NUMBERS.sub(" ", _PARCEL_WORD.sub(" ", normalize(description or "")))
    return merchant_key(text)


def _close(a: Decimal, b: Decimal) -> bool:
    return abs(abs(a) - abs(b)) <= max(Decimal("0.10"), abs(b) * Decimal("0.01"))


def same_series(a_desc: str, a_amount: Decimal, a_total: int | None,
                b_desc: str, b_amount: Decimal, b_total: int | None) -> bool:
    if not a_total or a_total != b_total:
        return False
    key = series_key(a_desc)
    return bool(key) and key == series_key(b_desc) and _close(a_amount, b_amount)


class _Row:
    """O que precisa de um lançamento para achar a série (novo ou já gravado)."""

    __slots__ = ("description", "amount", "kind", "no", "total", "date", "category_id")

    def __init__(self, description, amount, kind, no, total, date, category_id) -> None:
        self.description, self.amount, self.kind = description, amount, kind
        self.no, self.total, self.date, self.category_id = no, total, date, category_id


async def _history(session: AsyncSession, account_id: uuid.UUID, since: dt.date,
                   exclude: Iterable[uuid.UUID] = ()) -> list[_Row]:
    excluded = set(exclude)
    rows = await session.scalars(select(Transaction).where(
        Transaction.account_id == account_id,
        Transaction.deleted_at.is_(None),
        Transaction.installment_total.is_not(None),
        Transaction.category_id.is_not(None),
        Transaction.kind.in_(CATEGORIZED_KINDS),
        Transaction.date >= since,
    ))
    return [_Row(t.description, t.amount, t.kind, t.installment_no, t.installment_total, t.date, t.category_id)
            for t in rows if t.id not in excluded]


def _pick(rows: Sequence[_Row], description: str, amount: Decimal, kind: str, no: int, total: int,
          date: dt.date) -> uuid.UUID | None:
    """Categoria da parcela anterior mais próxima da mesma compra (ou, sem anterior, da seguinte)."""
    best: _Row | None = None
    for r in rows:
        if r.kind != kind or r.no == no or not same_series(description, amount, total,
                                                           r.description, r.amount, r.total):
            continue
        if not _plausible(date, no, r.date, r.no):
            continue
        if best is None or (r.no < no, -abs(no - r.no)) > (best.no < no, -abs(no - best.no)):
            best = r
    return best.category_id if best else None


def _plausible(date: dt.date, no: int, other_date: dt.date, other_no: int) -> bool:
    """A parcela k veio uns (no-k) meses antes — ou na mesma data, quando o banco lança todas com
    a data da compra. Evita juntar duas compras iguais feitas em épocas diferentes."""
    months = (date.year - other_date.year) * 12 + date.month - other_date.month
    return abs(months - (no - other_no)) <= 1 or abs((date - other_date).days) <= 3


def _since(dates: Iterable[dt.date], totals: Iterable[int]) -> dt.date:
    oldest = min(dates)
    months = max(totals, default=1) + 1
    return oldest - dt.timedelta(days=31 * months)


async def categories_for(session: AsyncSession, account_id: uuid.UUID,
                         items: Sequence) -> list[uuid.UUID | None]:
    """Para cada item novo (com ``description, amount, kind, installment_no, installment_total, date``),
    a categoria já dada à mesma compra; ``None`` quando não é parcela ou a compra é nova."""
    wanted = [i for i in items if i.installment_total and i.installment_no and i.kind in CATEGORIZED_KINDS]
    if not wanted:
        return [None] * len(items)
    history = await _history(session, account_id, _since((i.date for i in wanted),
                                                          (i.installment_total for i in wanted)))
    return [
        _pick(history, i.description, i.amount, i.kind, i.installment_no, i.installment_total, i.date)
        if (i.installment_total and i.installment_no and i.kind in CATEGORIZED_KINDS) else None
        for i in items
    ]


async def fill_uncategorized(session: AsyncSession, account_id: uuid.UUID,
                             created: Sequence[Transaction]) -> list[Transaction]:
    """Depois de gravar: parcelas que ficaram sem categoria herdam a da mesma compra (de antes ou
    do próprio lote, quando um extrato de vários meses traz a 1ª e a 2ª parcela juntas)."""
    empty = [t for t in created if t.category_id is None and t.installment_total and t.installment_no
             and t.kind in CATEGORIZED_KINDS]
    if not empty:
        return []
    history = await _history(session, account_id, _since((t.date for t in empty),
                                                          (t.installment_total for t in empty)))
    filled: list[Transaction] = []
    for t in empty:
        category = _pick(history, t.description, t.amount, t.kind, t.installment_no, t.installment_total, t.date)
        if category is not None:
            t.category_id = category
            t.categorization_source = SOURCE
            history.append(_Row(t.description, t.amount, t.kind, t.installment_no, t.installment_total,
                                t.date, category))
            filled.append(t)
    return filled


async def propagate(session: AsyncSession, transaction: Transaction,
                    previous: uuid.UUID | None) -> list[Transaction]:
    """A pessoa mudou a categoria de uma parcela: as outras parcelas da mesma compra que estavam
    com a categoria antiga (ou sem nenhuma) passam para a nova."""
    if not (transaction.installment_total and transaction.installment_no and transaction.category_id
            and transaction.kind in CATEGORIZED_KINDS):
        return []
    total = transaction.installment_total
    start = transaction.date - dt.timedelta(days=31 * (total + 1))
    end = transaction.date + dt.timedelta(days=31 * (total + 1))
    rows = await session.scalars(select(Transaction).where(
        Transaction.account_id == transaction.account_id,
        Transaction.id != transaction.id,
        Transaction.deleted_at.is_(None),
        Transaction.installment_total == total,
        Transaction.kind == transaction.kind,
        Transaction.date >= start, Transaction.date <= end,
    ))
    changed: list[Transaction] = []
    for t in rows:
        if t.category_id == transaction.category_id or (t.category_id is not None and t.category_id != previous):
            continue
        if t.installment_no is None or t.installment_no == transaction.installment_no:
            continue
        if not same_series(transaction.description, transaction.amount, total, t.description, t.amount, total):
            continue
        if not _plausible(t.date, t.installment_no, transaction.date, transaction.installment_no):
            continue
        t.category_id = transaction.category_id
        t.categorization_source = SOURCE
        changed.append(t)
    return changed
