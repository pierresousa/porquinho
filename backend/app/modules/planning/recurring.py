"""Descobre contas fixas nos extratos: o mesmo lançamento, todo mês, com valor parecido.

Regras (6 meses completos anteriores):
- agrupa despesas que não são parcelas pela descrição normalizada (sem números, datas,
  prefixos como "PAG*", "PIX ENVIADO", "DEB AUT");
- o grupo precisa aparecer em pelo menos 3 meses diferentes, uma vez por mês no máximo
  em média, com valores a até 25% da mediana;
- fica de fora o que já parece uma conta cadastrada (mesma palavra-chave ou mesmo valor
  e categoria) e o que a pessoa já recusou.
"""

import datetime as dt
import re
import statistics
import unicodedata
import uuid
from collections import Counter, defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.accounts.visibility import in_scope
from app.modules.categories.models import Category
from app.modules.planning.models import BillSuggestionDismissal, RecurringBill
from app.modules.salary.service import add_months, first_of_month, q
from app.modules.transactions.models import Transaction

LOOKBACK = 6
MIN_MONTHS = 3
SPREAD = Decimal("0.25")
NOISE = {
    "PAG", "PAGTO", "PAGAMENTO", "PIX", "ENVIADO", "ENVIADA", "TRANSF", "TRANSFERENCIA", "DEB", "DEBITO", "AUT",
    "AUTOMATICO", "COMPRA", "CARTAO", "TED", "DOC", "BOLETO", "TIT", "TITULO", "CONTA", "PARC", "DA", "DE", "DO",
    "E", "EM", "PARA", "SA", "LTDA", "ME", "EIRELI", "BR", "BRA", "SAO", "PAULO", "SP", "RJ", "INT", "NET",
}


def normalize(description: str) -> str:
    text = unicodedata.normalize("NFKD", description).encode("ascii", "ignore").decode().upper()
    text = re.sub(r"[^A-Z ]+", " ", text)
    words = [w for w in text.split() if len(w) > 1 and w not in NOISE]
    return " ".join(words[:3])


def _title(description: str) -> str:
    clean = re.sub(r"\s+", " ", re.sub(r"[*\d/.\-]+", " ", description)).strip()
    return clean.title()[:120] or description[:120]


def _similar(key: str, bill: RecurringBill) -> bool:
    words = set(key.split())
    return bool(words & set(normalize(bill.description).split()))


async def suggestions(session: AsyncSession, workspace_id: uuid.UUID, today: dt.date | None = None) -> list[dict]:
    today = today or dt.date.today()
    current = first_of_month(today)
    start = add_months(current, -LOOKBACK)
    rows = await session.scalars(
        select(Transaction).where(
            in_scope(workspace_id),
            Transaction.deleted_at.is_(None),
            Transaction.kind == "expense",
            Transaction.installment_total.is_(None),
            Transaction.date >= start,
            Transaction.date < current,
        ).order_by(Transaction.date)
    )
    groups: dict[str, list[Transaction]] = defaultdict(list)
    for t in rows:
        key = normalize(t.description)
        if key:
            groups[key].append(t)

    bills = list(await session.scalars(select(RecurringBill).where(RecurringBill.workspace_id == workspace_id)))
    dismissed = set(await session.scalars(
        select(BillSuggestionDismissal.key).where(BillSuggestionDismissal.workspace_id == workspace_id)
    ))
    out = []
    for key, txs in groups.items():
        if key in dismissed:
            continue
        months = {first_of_month(t.date) for t in txs}
        if len(months) < MIN_MONTHS or len(txs) > len(months) * 1.5:
            continue
        values = [-t.amount for t in txs]
        median = Decimal(str(statistics.median(values)))
        if median <= 0 or any(abs(v - median) > median * SPREAD for v in values):
            continue
        category_id = Counter(t.category_id for t in txs).most_common(1)[0][0]
        if any(
            b.is_active and (_similar(key, b) or (
                b.category_id == category_id and abs(b.amount - median) <= median * Decimal("0.1")))
            for b in bills
        ):
            continue
        last = txs[-1]
        out.append({
            "key": key,
            "description": _title(last.description),
            "amount": q(-last.amount),
            "median": q(median),
            "day_of_month": int(statistics.median(t.date.day for t in txs)),
            "category_id": category_id,
            "months": len(months),
            "last_date": last.date,
        })
    cats = {}
    ids = [s["category_id"] for s in out if s["category_id"]]
    if ids:
        cats = {c.id: c for c in await session.scalars(select(Category).where(Category.id.in_(ids)))}
    for s in out:
        s["category"] = cats.get(s.pop("category_id"))
    out.sort(key=lambda s: (-s["months"], -s["median"]))
    return out[:15]


async def dismiss(session: AsyncSession, workspace_id: uuid.UUID, key: str) -> None:
    session.add(BillSuggestionDismissal(workspace_id=workspace_id, key=key[:80]))
    await session.flush()
