"""Aplicações e resgates: o que entrou e saiu dos investimentos, mês a mês.

Usa os lançamentos do tipo Investimento (aplicação, resgate, rebalanceamento) das contas que o
espaço enxerga. Também acha lançamentos antigos que parecem aplicação/resgate mas ficaram como
transferência, despesa ou ganho, para converter de uma vez.
"""

import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.accounts.models import FinancialAccount
from app.modules.accounts.visibility import in_scope
from app.modules.imports.parsing.text import looks_like_investment
from app.modules.investments.schemas import FlowCandidate, FlowMonth, FlowsOut
from app.modules.transactions.models import Transaction
from app.modules.transactions.schemas import Ref, investment_action

ZERO = Decimal("0.00")  # sempre com centavos na resposta
CANDIDATE_KINDS = ("transfer", "expense", "income")


def _add_months(day: dt.date, n: int) -> dt.date:
    m = day.month - 1 + n
    return dt.date(day.year + m // 12, m % 12 + 1, 1)


async def flows(session: AsyncSession, ws: uuid.UUID, months: int, today: dt.date | None = None) -> FlowsOut:
    today = today or dt.date.today()
    first = _add_months(today.replace(day=1), -(months - 1))
    rows = list(await session.execute(
        select(Transaction.date, Transaction.amount, Transaction.investment_action).where(
            in_scope(ws), Transaction.deleted_at.is_(None), Transaction.kind == "investment",
            Transaction.split_parent_id.is_(None), Transaction.date >= first, Transaction.date <= today)))
    by_month = {_add_months(first, i): {"applied": ZERO, "redeemed": ZERO, "rebalanced_out": ZERO,
                                        "rebalanced_in": ZERO} for i in range(months)}
    for day, amount, action in rows:
        bucket = by_month.get(day.replace(day=1))
        if bucket is None:
            continue
        action = action or investment_action("investment", amount, None)
        if action == "rebalance":
            bucket["rebalanced_out" if amount < 0 else "rebalanced_in"] += abs(amount)
        elif amount < 0:
            bucket["applied"] += -amount
        else:
            bucket["redeemed"] += amount
    out = []
    for month, b in sorted(by_month.items()):
        net = b["applied"] - b["redeemed"] + b["rebalanced_out"] - b["rebalanced_in"]
        out.append(FlowMonth(month=month.strftime("%Y-%m"), net=net, **b))
    return FlowsOut(
        months=out,
        applied=sum((m.applied for m in out), ZERO),
        redeemed=sum((m.redeemed for m in out), ZERO),
        net=sum((m.net for m in out), ZERO),
        candidates=await candidates_count(session, ws),
    )


async def _candidates(session: AsyncSession, ws: uuid.UUID) -> list[Transaction]:
    envelope_accounts = select(FinancialAccount.id).where(FinancialAccount.type == "envelope")
    txs = await session.scalars(select(Transaction).where(
        in_scope(ws), Transaction.deleted_at.is_(None), Transaction.kind.in_(CANDIDATE_KINDS),
        Transaction.split_parent_id.is_(None), Transaction.account_id.not_in(envelope_accounts),
    ).order_by(Transaction.date.desc()))
    return [t for t in txs if looks_like_investment(t.description)]


async def candidates_count(session: AsyncSession, ws: uuid.UUID) -> int:
    return len(await _candidates(session, ws))


async def candidates(session: AsyncSession, ws: uuid.UUID) -> list[FlowCandidate]:
    txs = (await _candidates(session, ws))[:500]
    names = {a.id: a.name for a in await session.scalars(
        select(FinancialAccount).where(FinancialAccount.id.in_({t.account_id for t in txs})))} if txs else {}
    return [FlowCandidate(id=t.id, date=t.date, description=t.description, amount=t.amount, kind=t.kind,
                          account=Ref(id=t.account_id, name=names.get(t.account_id, "Conta")),
                          action=investment_action("investment", t.amount, None)) for t in txs]


async def convert(session: AsyncSession, ws: uuid.UUID, ids: list[uuid.UUID]) -> int:
    """Vira Investimento (aplicação se saiu dinheiro, resgate se entrou). Só candidatos do espaço."""
    allowed = {t.id: t for t in await _candidates(session, ws)}
    count = 0
    for tx_id in ids:
        t = allowed.get(tx_id)
        if t is None:
            continue
        t.kind = "investment"
        t.investment_action = investment_action("investment", t.amount, None)
        t.category_id = None
        t.categorization_source = "manual"
        t.envelope_id = None
        t.envelope_locked = False
        count += 1
    await session.flush()
    return count
