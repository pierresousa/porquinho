"""Revisão do mês: tudo o que falta para o mês ficar em dia, numa lista só."""

import datetime as dt
import uuid
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.accounts.visibility import account_filter, in_scope
from app.modules.accounts.models import FinancialAccount
from app.modules.categorization.normalizer import merchant_key
from app.modules.insights import service as insights
from app.modules.insights.schemas import DuplicatePair, ReviewEnvelope, ReviewOut, ReviewTx
from app.modules.planning import recurring
from app.modules.planning.models import BillSuggestionDismissal
from app.modules.reminders import service as reminders
from app.modules.transactions.models import Transaction
from app.modules.workspaces.models import Workspace

DUP_DAYS = 2


def dup_key(a: uuid.UUID, b: uuid.UUID) -> str:
    x, y = sorted((str(a), str(b)))
    return f"dup:{x}:{y}"


def _tx(t: Transaction, names: dict[uuid.UUID, str]) -> ReviewTx:
    return ReviewTx(id=t.id, date=t.date, description=t.description, amount=t.amount, kind=t.kind,
                    account=names.get(t.account_id, ""), imported=t.import_batch_id is not None)


def find_duplicates(txs: list[Transaction], dismissed: set[str]) -> list[tuple[Transaction, Transaction]]:
    """Mesmo valor, até 2 dias de diferença e origens diferentes (outro extrato ou digitado à mão).

    Duas compras iguais no mesmo extrato são legítimas (dois Ubers de R$ 12,55) e não contam.
    Em contas diferentes, só se a descrição também bater.
    """
    by_amount: dict = defaultdict(list)
    for t in txs:
        if t.kind in ("expense", "income", "refund", "fund") and not (t.envelope_id and t.envelope_locked):
            by_amount[t.amount].append(t)
    pairs, used = [], set()
    for group in by_amount.values():
        group.sort(key=lambda t: t.date)
        for i, a in enumerate(group):
            for b in group[i + 1:]:
                if (b.date - a.date).days > DUP_DAYS:
                    break
                if a.id in used or b.id in used or dup_key(a.id, b.id) in dismissed:
                    continue
                if a.import_batch_id and a.import_batch_id == b.import_batch_id:
                    continue
                if a.account_id != b.account_id and merchant_key(a.description) != merchant_key(b.description):
                    continue
                pairs.append((a, b))
                used.update((a.id, b.id))
    return pairs


async def review(session: AsyncSession, workspace: Workspace, month: dt.date, today: dt.date | None = None) -> ReviewOut:
    today = today or dt.date.today()
    ws = workspace.id
    start, end = month, insights.last_of(month)
    names = {a.id: a.name for a in await session.scalars(
        select(FinancialAccount).where(account_filter(ws)))}
    txs = list(await session.scalars(
        select(Transaction).where(in_scope(ws), Transaction.deleted_at.is_(None),
                                  Transaction.date >= start - dt.timedelta(days=DUP_DAYS), Transaction.date <= end)
        .order_by(Transaction.date)
    ))
    in_month = [t for t in txs if t.date >= start]
    uncategorized = [t for t in in_month if t.category_id is None and t.kind in ("expense", "income", "refund")]
    dismissed = set(await session.scalars(
        select(BillSuggestionDismissal.key).where(BillSuggestionDismissal.workspace_id == ws,
                                                  BillSuggestionDismissal.key.like("dup:%"))))
    dups = [(a, b) for a, b in find_duplicates(txs, dismissed) if b.date >= start]
    bills = await recurring.suggestions(session, ws, today)
    # Só o que é daquele mês (ou de antes): ao olhar outubro, o extrato de novembro não aparece.
    statements = [r for r in await reminders.pending(session, ws, today) if r.since <= end]
    prev = insights.add_months(month, -1)
    close = await insights.month_close(session, workspace, prev)

    from app.modules.envelopes import service as envelopes

    missing_env = []
    if month == today.replace(day=1):
        missing_env = [ReviewEnvelope(id=e.id, name=e.name, missing=e.missing_this_month)
                       for e in (await envelopes.overview(session, ws, today)).envelopes if e.missing_this_month > 0]
    from app.modules.openfinance.service import workspace_notices

    of_notices = [n.text for n in await workspace_notices(session, ws, today)] if month == today.replace(day=1) else []
    items_open = sum([bool(uncategorized), bool(dups), bool(bills), bool(statements), bool(missing_env),
                      bool(of_notices)])
    return ReviewOut(
        month=month.strftime("%Y-%m"),
        uncategorized_count=len(uncategorized),
        uncategorized=[_tx(t, names) for t in sorted(uncategorized, key=lambda t: t.amount)[:30]],
        duplicates=[DuplicatePair(key=dup_key(a.id, b.id), a=_tx(a, names), b=_tx(b, names)) for a, b in dups[:20]],
        bill_suggestions=[{"key": s["key"], "description": s["description"], "amount": s["amount"],
                           "day_of_month": s["day_of_month"]} for s in bills[:5]],
        bill_suggestions_count=len(bills),
        statements=[{"account_id": r.account_id, "account_name": r.account_name, "text": r.text} for r in statements],
        previous_month=prev.strftime("%Y-%m"),
        previous_headline=close.headline if close.transactions else None,
        open_items=items_open,
        envelopes=missing_env,
        open_finance=of_notices,
    )
