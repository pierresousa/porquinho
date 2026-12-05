"""Saldo das contas a partir de fotos ("saldo em tal dia") e dos lançamentos.

- Uma foto vale para o fim do dia. O saldo de outro dia = foto + lançamentos entre as duas datas.
  Aqui entram TODOS os lançamentos (inclusive pagamento de fatura e transferências), porque
  todos mexem no dinheiro da conta.
- Estimativa de hoje: a foto mais recente + o que foi lançado depois dela, até o último lançamento
  conhecido (não dá para saber o que ainda não foi importado).
- Conferência: entre duas fotos seguidas, os lançamentos precisam explicar a diferença. Se não
  explicam, falta algo (ou há algo duplicado) naquele período.
"""

import datetime as dt
import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.accounts.visibility import account_filter
from app.modules.accounts.models import AccountBalance, FinancialAccount
from app.modules.transactions.models import Transaction

ZERO = Decimal("0")
CENT = Decimal("0.01")
TRACKED = ("checking", "cash")


@dataclass
class Gap:
    date_from: dt.date
    date_to: dt.date
    expected: Decimal
    reported: Decimal
    diff: Decimal  # reported − expected


@dataclass
class AccountBalanceView:
    account: FinancialAccount
    snapshots: list[AccountBalance]
    estimate: Decimal | None
    as_of: dt.date | None
    gaps: list[Gap]


async def _movement(session: AsyncSession, account_id: uuid.UUID, after: dt.date, until: dt.date) -> Decimal:
    """Soma dos lançamentos com data em (after, until]."""
    total = await session.scalar(
        select(func.sum(Transaction.amount)).where(
            Transaction.account_id == account_id, Transaction.deleted_at.is_(None),
            Transaction.date > after, Transaction.date <= until,
        )
    )
    return Decimal(total or 0)


def _pick(snaps: list[AccountBalance]) -> list[AccountBalance]:
    """Uma foto por dia: a informada à mão vale mais que a do extrato; depois, a mais recente."""
    by_day: dict[dt.date, AccountBalance] = {}
    for s in sorted(snaps, key=lambda s: (s.source == "manual", s.created_at or dt.datetime.min.replace(tzinfo=dt.UTC))):
        by_day[s.date] = s
    return [by_day[d] for d in sorted(by_day)]


async def view(session: AsyncSession, account: FinancialAccount) -> AccountBalanceView:
    snaps = list(await session.scalars(select(AccountBalance).where(AccountBalance.account_id == account.id)))
    ordered = _pick(snaps)
    if not ordered:
        return AccountBalanceView(account, [], None, None, [])
    gaps = []
    for a, b in zip(ordered, ordered[1:], strict=False):
        expected = a.amount + await _movement(session, account.id, a.date, b.date)
        if abs(b.amount - expected) >= CENT:
            gaps.append(Gap(a.date, b.date, expected.quantize(CENT), b.amount, (b.amount - expected).quantize(CENT)))
    last = ordered[-1]
    last_tx = await session.scalar(
        select(func.max(Transaction.date)).where(Transaction.account_id == account.id, Transaction.deleted_at.is_(None))
    )
    as_of = max(last.date, last_tx) if last_tx else last.date
    estimate = (last.amount + await _movement(session, account.id, last.date, as_of)).quantize(CENT)
    return AccountBalanceView(account, sorted(snaps, key=lambda s: s.date, reverse=True), estimate, as_of, gaps)


async def workspace_views(session: AsyncSession, workspace_id: uuid.UUID) -> list[AccountBalanceView]:
    accounts = await session.scalars(
        select(FinancialAccount).where(account_filter(workspace_id),
                                       FinancialAccount.archived_at.is_(None),
                                       FinancialAccount.type.in_(TRACKED))
        .order_by(FinancialAccount.created_at)
    )
    return [await view(session, a) for a in accounts]
