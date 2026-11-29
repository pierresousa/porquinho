"""Números do dashboard.

Regras de totais (iguais às da lista de transações):
- ganhos = soma dos lançamentos ``income``;
- despesas = soma de ``expense`` menos ``refund`` (estornos abatem gastos);
- ``transfer`` e ``card_payment`` ficam de fora.
"""

import calendar
import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import TIMESTAMP, case, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.categories.models import Category
from app.modules.salary.service import active_promises, promised_income
from app.modules.dashboard.schemas import (
    CategorySlice,
    DashboardOut,
    DayPoint,
    Goal,
    MonthPoint,
)
from app.modules.transactions.models import Transaction
from app.modules.transactions.schemas import CategoryRef
from app.modules.workspaces.models import Workspace

CENT = Decimal("0.01")
RATE = Decimal("0.0001")
AT_RISK_FROM = Decimal("0.85")
MAX_DAILY_RANGE = 62

_income = case((Transaction.kind == "income", Transaction.amount), else_=0)
_expense = case((Transaction.kind.in_(["expense", "refund"]), -Transaction.amount), else_=0)


def _d(value) -> Decimal:
    return Decimal(value or 0).quantize(CENT)


def month_bounds(day: dt.date) -> tuple[dt.date, dt.date]:
    last = calendar.monthrange(day.year, day.month)[1]
    return day.replace(day=1), day.replace(day=last)


def _add_months(day: dt.date, months: int) -> dt.date:
    index = day.year * 12 + day.month - 1 + months
    return dt.date(index // 12, index % 12 + 1, 1)


def compute_goal(pct: Decimal | None, income: Decimal, expense: Decimal) -> Goal:
    savings_rate = ((income - expense) / income).quantize(RATE) if income > 0 else None
    if pct is None:
        return Goal(pct=None, status="no_goal", savings_rate=savings_rate, spending_limit=None,
                    remaining=None, used_pct=None)
    if income <= 0:
        return Goal(pct=pct, status="no_income", savings_rate=None, spending_limit=None,
                    remaining=None, used_pct=None)
    limit = (income * (1 - pct / 100)).quantize(CENT)
    used = (expense / limit).quantize(RATE) if limit > 0 else None
    if expense > limit:
        status = "over"
    elif used is not None and used >= AT_RISK_FROM:
        status = "at_risk"
    else:
        status = "on_track"
    return Goal(pct=pct, status=status, savings_rate=savings_rate, spending_limit=limit,
                remaining=max(limit - expense, Decimal("0.00")), used_pct=used)


async def summary(
    session: AsyncSession,
    workspace: Workspace,
    date_from: dt.date,
    date_to: dt.date,
    months: int = 12,
) -> DashboardOut:
    base = [Transaction.workspace_id == workspace.id, Transaction.deleted_at.is_(None)]
    in_range = [*base, Transaction.date >= date_from, Transaction.date <= date_to]

    income, expense, count = (
        await session.execute(
            select(func.sum(_income), func.sum(_expense), func.count()).where(*in_range)
        )
    ).one()
    income, expense = _d(income), _d(expense)

    # ---- gastos por categoria (despesas − estornos)
    rows = await session.execute(
        select(Transaction.category_id, func.sum(-Transaction.amount), func.count())
        .where(*in_range, Transaction.kind.in_(["expense", "refund"]))
        .group_by(Transaction.category_id)
    )
    totals = [(cat_id, _d(amount), n) for cat_id, amount, n in rows if _d(amount) > 0]
    cat_ids = [c for c, _, _ in totals if c is not None]
    categories = {}
    if cat_ids:
        categories = {c.id: c for c in await session.scalars(select(Category).where(Category.id.in_(cat_ids)))}
    spent = sum((amount for _, amount, _ in totals), Decimal("0"))
    by_category = sorted(
        (
            CategorySlice(
                category=(
                    CategoryRef(id=c.id, name=c.name, icon=c.icon, color=c.color)
                    if (c := categories.get(cat_id)) is not None
                    else None
                ),
                amount=amount,
                share=(amount / spent).quantize(RATE) if spent > 0 else Decimal("0"),
                count=n,
            )
            for cat_id, amount, n in totals
        ),
        key=lambda s: s.amount,
        reverse=True,
    )

    # ---- evolução mensal (últimos N meses até o fim do período)
    first_month = _add_months(date_to.replace(day=1), -(months - 1))
    month_col = func.date_trunc("month", cast(Transaction.date, TIMESTAMP))
    rows = await session.execute(
        select(month_col, func.sum(_income), func.sum(_expense))
        .where(*base, Transaction.date >= first_month, Transaction.date <= date_to)
        .group_by(month_col)
    )
    by_month = {m.strftime("%Y-%m"): (_d(i), _d(e)) for m, i, e in rows}
    monthly = []
    for offset in range(months):
        key = _add_months(first_month, offset).strftime("%Y-%m")
        m_income, m_expense = by_month.get(key, (Decimal("0.00"), Decimal("0.00")))
        monthly.append(
            MonthPoint(
                month=key,
                income=m_income,
                expense=m_expense,
                net=m_income - m_expense,
                savings_rate=((m_income - m_expense) / m_income).quantize(RATE) if m_income > 0 else None,
            )
        )

    # ---- ritmo diário de gastos (só para períodos curtos)
    daily: list[DayPoint] = []
    if (date_to - date_from).days < MAX_DAILY_RANGE:
        rows = await session.execute(
            select(Transaction.date, func.sum(_expense)).where(*in_range).group_by(Transaction.date)
        )
        per_day = {day: _d(amount) for day, amount in rows}
        running = Decimal("0.00")
        day = date_from
        while day <= date_to:
            spent_today = per_day.get(day, Decimal("0.00"))
            running += spent_today
            daily.append(DayPoint(date=day, expense=spent_today, cumulative=running))
            day += dt.timedelta(days=1)

    # Mês atual/futuro inteiro: se o salário prometido ainda não caiu, a meta usa a promessa.
    expected = None
    today = dt.date.today()
    if (date_from, date_to) == month_bounds(date_from) and date_from >= today.replace(day=1):
        expected = promised_income(await active_promises(session, workspace.id), date_from)
    basis = expected if expected is not None and expected > income else income
    goal = compute_goal(workspace.savings_goal_pct, basis, expense)
    goal.expected_income = expected
    goal.income_basis = "promised" if basis != income else "actual"

    return DashboardOut(
        date_from=date_from,
        date_to=date_to,
        income=income,
        expense=expense,
        net=income - expense,
        transactions=int(count or 0),
        goal=goal,
        by_category=by_category,
        monthly=monthly,
        daily=daily,
    )


async def workspace_by_id(session: AsyncSession, workspace_id: uuid.UUID) -> Workspace | None:
    return await session.get(Workspace, workspace_id)


async def by_member(session: AsyncSession, workspace_id: uuid.UUID, date_from: dt.date, date_to: dt.date):
    """Gastos por pessoa: quem importou ou lançou (o "por Fulano" da lista de transações).

    Se o lançamento não tem autor (ex.: a pessoa saiu do grupo), usa quem cadastrou a conta.
    """
    from app.modules.accounts.models import FinancialAccount
    from app.modules.auth.models import User
    from app.modules.dashboard.schemas import MemberSpending
    from app.modules.workspaces.models import WorkspaceMember

    person = func.coalesce(Transaction.created_by, FinancialAccount.created_by)
    rows = await session.execute(
        select(person, func.sum(_expense), func.sum(_income))
        .join(FinancialAccount, FinancialAccount.id == Transaction.account_id)
        .where(Transaction.workspace_id == workspace_id, Transaction.deleted_at.is_(None),
               Transaction.date >= date_from, Transaction.date <= date_to)
        .group_by(person)
    )
    totals = {uid: (_d(e), _d(i)) for uid, e, i in rows}
    members = await session.execute(
        select(User.id, User.name).join(WorkspaceMember, WorkspaceMember.user_id == User.id)
        .where(WorkspaceMember.workspace_id == workspace_id).order_by(WorkspaceMember.joined_at)
    )
    spent = sum((e for e, _ in totals.values()), Decimal("0"))
    out = []
    for uid, name in members:
        e, i = totals.pop(uid, (Decimal("0.00"), Decimal("0.00")))
        out.append(MemberSpending(user_id=uid, name=name, expense=e, income=i,
                                  share=(e / spent).quantize(RATE) if spent > 0 else Decimal("0")))
    rest_e = sum((e for e, _ in totals.values()), Decimal("0"))
    rest_i = sum((i for _, i in totals.values()), Decimal("0"))
    if rest_e or rest_i:
        out.append(MemberSpending(user_id=None, name="Ex-membros ou sem dono", expense=rest_e, income=rest_i,
                                  share=(rest_e / spent).quantize(RATE) if spent > 0 else Decimal("0")))
    out.sort(key=lambda m: m.expense, reverse=True)
    return out
