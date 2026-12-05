"""Relatório de um período (um ano, ou datas escolhidas): mês a mês, por categoria e por estabelecimento.

Mesmas regras de totais do dashboard: ganhos = ``income``; despesas = ``expense`` − ``refund``;
transferências e pagamentos de fatura ficam de fora.
"""

import calendar
import datetime as dt
import uuid
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.accounts.visibility import in_scope
from app.modules.categories.models import Category
from app.modules.categorization.normalizer import merchant_key
from app.modules.reports.schemas import (
    CategoryRow,
    MerchantRow,
    PeriodTotals,
    ReportMonth,
    ReportOut,
    TopExpense,
)
from app.modules.transactions.models import Transaction
from app.modules.transactions.schemas import CategoryRef

CENT = Decimal("0.01")
RATE = Decimal("0.0001")
ZERO = Decimal("0.00")
MAX_MONTHS = 60


def _q(value: Decimal) -> Decimal:
    return Decimal(value).quantize(CENT)


def month_list(date_from: dt.date, date_to: dt.date) -> list[str]:
    keys = []
    year, month = date_from.year, date_from.month
    while (year, month) <= (date_to.year, date_to.month):
        keys.append(f"{year:04d}-{month:02d}")
        month += 1
        if month > 12:
            year, month = year + 1, 1
    return keys


def _last_day(year: int, month: int) -> dt.date:
    return dt.date(year, month, calendar.monthrange(year, month)[1])


def previous_period(date_from: dt.date, date_to: dt.date) -> tuple[dt.date, dt.date]:
    """Período anterior equivalente: meses inteiros → os N meses anteriores; senão, os N dias anteriores."""
    whole_months = date_from.day == 1 and date_to == _last_day(date_to.year, date_to.month)
    if whole_months:
        n = len(month_list(date_from, date_to))
        index = date_from.year * 12 + date_from.month - 1 - n
        start = dt.date(index // 12, index % 12 + 1, 1)
        return start, date_from - dt.timedelta(days=1)
    span = (date_to - date_from).days + 1
    prev_to = date_from - dt.timedelta(days=1)
    return prev_to - dt.timedelta(days=span - 1), prev_to


async def _transactions(session: AsyncSession, workspace_id: uuid.UUID, date_from: dt.date, date_to: dt.date):
    return list(
        await session.scalars(
            select(Transaction).where(
                in_scope(workspace_id),
                Transaction.deleted_at.is_(None),
                Transaction.date >= date_from,
                Transaction.date <= date_to,
                Transaction.kind.in_(["income", "expense", "refund"]),
            )
        )
    )


def _ref(c: Category | None) -> CategoryRef | None:
    return CategoryRef(id=c.id, name=c.name, icon=c.icon, color=c.color) if c is not None else None


def _category_rows(
    groups: dict, keys: list[str], categories: dict, total: Decimal
) -> list[CategoryRow]:
    rows = []
    n = len(keys)
    for cat_id, data in groups.items():
        amount = _q(sum(data["months"].values(), ZERO))
        if amount <= 0:
            continue
        rows.append(
            CategoryRow(
                category=_ref(categories.get(cat_id)),
                total=amount,
                share=(amount / total).quantize(RATE) if total > 0 else ZERO,
                monthly_average=_q(amount / n),
                by_month=[_q(data["months"].get(k, ZERO)) for k in keys],
                count=data["count"],
            )
        )
    return sorted(rows, key=lambda r: r.total, reverse=True)


async def report(session: AsyncSession, workspace_id: uuid.UUID, date_from: dt.date, date_to: dt.date) -> ReportOut:
    keys = month_list(date_from, date_to)
    txs = await _transactions(session, workspace_id, date_from, date_to)

    by_month: dict[str, list[Decimal]] = {k: [ZERO, ZERO] for k in keys}
    expense_groups: dict = defaultdict(lambda: {"months": defaultdict(lambda: ZERO), "count": 0})
    income_groups: dict = defaultdict(lambda: {"months": defaultdict(lambda: ZERO), "count": 0})
    merchants: dict[str, list] = {}
    expenses = []
    for tx in txs:
        key = tx.date.strftime("%Y-%m")
        if tx.kind == "income":
            by_month[key][0] += tx.amount
            g = income_groups[tx.category_id]
            g["months"][key] += tx.amount
            g["count"] += 1
            continue
        spent = -tx.amount  # despesa positiva; estorno negativo
        by_month[key][1] += spent
        g = expense_groups[tx.category_id]
        g["months"][key] += spent
        g["count"] += 1
        mk = merchant_key(tx.description) or tx.description.lower()
        entry = merchants.setdefault(mk, [tx.description, ZERO, 0])
        entry[1] += spent
        entry[2] += 1
        if tx.kind == "expense":
            expenses.append(tx)

    cat_ids = {c for c in [*expense_groups, *income_groups] if c is not None}
    categories = (
        {c.id: c for c in await session.scalars(select(Category).where(Category.id.in_(cat_ids)))} if cat_ids else {}
    )

    months = []
    for k in keys:
        inc, exp = _q(by_month[k][0]), _q(by_month[k][1])
        months.append(
            ReportMonth(
                month=k, income=inc, expense=exp, net=inc - exp,
                savings_rate=((inc - exp) / inc).quantize(RATE) if inc > 0 else None,
            )
        )
    income = _q(sum((m.income for m in months), ZERO))
    expense = _q(sum((m.expense for m in months), ZERO))
    with_data = [m for m in months if m.income or m.expense]
    best = max(with_data, key=lambda m: m.net).month if with_data else None
    worst = min(with_data, key=lambda m: m.net).month if with_data else None

    top_merchants = sorted(
        (MerchantRow(name=name, total=_q(total), count=count) for name, total, count in merchants.values() if total > 0),
        key=lambda m: m.total,
        reverse=True,
    )[:10]
    top_expenses = [
        TopExpense(date=tx.date, description=tx.description, amount=_q(-tx.amount),
                   category=_ref(categories.get(tx.category_id)))
        for tx in sorted(expenses, key=lambda t: t.amount)[:10]
    ]

    prev_from, prev_to = previous_period(date_from, date_to)
    prev_income = prev_expense = ZERO
    for tx in await _transactions(session, workspace_id, prev_from, prev_to):
        if tx.kind == "income":
            prev_income += tx.amount
        else:
            prev_expense += -tx.amount

    n = len(keys)
    return ReportOut(
        date_from=date_from,
        date_to=date_to,
        months=months,
        income=income,
        expense=expense,
        net=income - expense,
        savings_rate=((income - expense) / income).quantize(RATE) if income > 0 else None,
        monthly_income_avg=_q(income / n),
        monthly_expense_avg=_q(expense / n),
        transactions=len(txs),
        best_month=best,
        worst_month=worst,
        expense_by_category=_category_rows(expense_groups, keys, categories, expense),
        income_by_category=_category_rows(income_groups, keys, categories, income),
        top_merchants=top_merchants,
        top_expenses=top_expenses,
        previous=PeriodTotals(
            date_from=prev_from, date_to=prev_to, income=_q(prev_income), expense=_q(prev_expense),
            net=_q(prev_income - prev_expense),
        ),
    )
