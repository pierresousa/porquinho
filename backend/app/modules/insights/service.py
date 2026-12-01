"""Orçamentos por categoria, gastos fora do padrão e fechamento do mês.

Gastos = ``expense`` − ``refund`` (estornos abatem), como no dashboard.
"Média" = média dos meses completos anteriores que têm lançamentos (até 3).
"""

import calendar
import datetime as dt
import uuid
from collections import defaultdict
from decimal import ROUND_CEILING, Decimal

from sqlalchemy import TIMESTAMP, case, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.categories.models import Category
from app.modules.insights.models import CategoryBudget
from app.modules.insights.schemas import (
    Anomaly,
    BigExpense,
    BudgetOut,
    BudgetsOut,
    BudgetSuggestion,
    CategoryChange,
    MonthCloseOut,
)
from app.modules.transactions.models import Transaction
from app.modules.transactions.schemas import CategoryRef
from app.modules.workspaces.models import Workspace
from app.shared.errors import InvalidInput, NotFound
from app.shared.numbers import br

ZERO = Decimal("0")
CENT = Decimal("0.01")
RATE = Decimal("0.0001")
WARNING_AT = Decimal("0.8")
HISTORY = 3
ABOVE_FACTOR = Decimal("1.3")
PACE_FACTOR = Decimal("1.5")
MIN_DIFF = Decimal("50")
MONTH_NAMES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro",
               "outubro", "novembro", "dezembro"]

_spent = case((Transaction.kind.in_(["expense", "refund"]), -Transaction.amount), else_=0)
_income = case((Transaction.kind == "income", Transaction.amount), else_=0)


def q(v: Decimal) -> Decimal:
    return v.quantize(CENT)


def first_of(day: dt.date) -> dt.date:
    return day.replace(day=1)


def add_months(day: dt.date, n: int) -> dt.date:
    m = day.month - 1 + n
    return dt.date(day.year + m // 12, m % 12 + 1, 1)


def last_of(month: dt.date) -> dt.date:
    return month.replace(day=calendar.monthrange(month.year, month.month)[1])


def parse_month(value: str | None, default: dt.date) -> dt.date:
    if not value:
        return first_of(default)
    try:
        return dt.datetime.strptime(value, "%Y-%m").date()
    except ValueError as exc:
        raise InvalidInput("Mês inválido. Use AAAA-MM.") from exc


def ref(c: Category | None) -> CategoryRef | None:
    return CategoryRef(id=c.id, name=c.name, icon=c.icon, color=c.color) if c else None


async def _by_category(session: AsyncSession, ws: uuid.UUID, start: dt.date, end: dt.date) -> dict:
    rows = await session.execute(
        select(Transaction.category_id, func.sum(_spent))
        .where(Transaction.workspace_id == ws, Transaction.deleted_at.is_(None),
               Transaction.date >= start, Transaction.date <= end,
               Transaction.kind.in_(["expense", "refund"]))
        .group_by(Transaction.category_id)
    )
    return {c: Decimal(v or 0) for c, v in rows}


async def _history(session: AsyncSession, ws: uuid.UUID, month: dt.date) -> tuple[dict, int]:
    """Média mensal por categoria nos meses completos anteriores (só meses com lançamentos)."""
    start = add_months(month, -HISTORY)
    month_col = func.date_trunc("month", cast(Transaction.date, TIMESTAMP))
    rows = await session.execute(
        select(month_col, Transaction.category_id, func.sum(_spent))
        .where(Transaction.workspace_id == ws, Transaction.deleted_at.is_(None),
               Transaction.date >= start, Transaction.date < month,
               Transaction.kind.in_(["expense", "refund"]))
        .group_by(month_col, Transaction.category_id)
    )
    totals: dict = defaultdict(lambda: ZERO)
    months = set()
    for m, cat, v in rows:
        months.add(m)
        totals[cat] += Decimal(v or 0)
    n = len(months)
    return ({c: q(v / n) for c, v in totals.items()} if n else {}), n


async def _categories(session: AsyncSession, ids) -> dict[uuid.UUID, Category]:
    ids = [i for i in ids if i]
    if not ids:
        return {}
    return {c.id: c for c in await session.scalars(select(Category).where(Category.id.in_(ids)))}


# ------------------------------------------------------------------ orçamentos


def _budget_out(b: CategoryBudget, cat: Category, spent: Decimal, avg: Decimal, day: int | None, days: int) -> BudgetOut:
    pct = (spent / b.amount).quantize(RATE) if b.amount else ZERO
    status = "over" if spent > b.amount else "warning" if pct >= WARNING_AT else "ok"
    projected = q(spent / day * days) if day else None
    return BudgetOut(
        category=ref(cat), amount=b.amount, spent=q(spent), remaining=q(b.amount - spent), pct=pct,
        status=status, projected=projected, average=avg,
    )


async def budgets(session: AsyncSession, ws: uuid.UUID, month: dt.date, today: dt.date | None = None) -> BudgetsOut:
    today = today or dt.date.today()
    end = last_of(month)
    current = month == first_of(today)
    day = today.day if current else None
    spent = await _by_category(session, ws, month, min(end, today) if current else end)
    avg, _ = await _history(session, ws, month)
    rows = list(await session.scalars(select(CategoryBudget).where(CategoryBudget.workspace_id == ws)))
    cats = await _categories(session, {b.category_id for b in rows} | set(avg))
    out = [
        _budget_out(b, cats[b.category_id], max(ZERO, spent.get(b.category_id, ZERO)), avg.get(b.category_id, ZERO),
                    day, end.day)
        for b in rows if b.category_id in cats
    ]
    out.sort(key=lambda b: (-b.pct, b.category.name))
    budgeted = {b.category_id for b in rows}
    suggestions = [
        BudgetSuggestion(category=ref(cats[c]), average=a,
                         suggested=(a / 50).quantize(Decimal("1"), rounding=ROUND_CEILING) * 50)
        for c, a in sorted(avg.items(), key=lambda kv: kv[1], reverse=True)
        if c in cats and c not in budgeted and a >= 50 and cats[c].kind == "expense"
    ][:6]
    return BudgetsOut(
        month=month.strftime("%Y-%m"), current=current, day=day, days_in_month=end.day,
        total_budget=q(sum((b.amount for b in out), ZERO)), total_spent=q(sum((b.spent for b in out), ZERO)),
        budgets=out, suggestions=suggestions,
    )


async def set_budget(session: AsyncSession, ws: uuid.UUID, category_id: uuid.UUID, amount: Decimal) -> None:
    cat = await session.scalar(
        select(Category).where(Category.id == category_id,
                               or_(Category.workspace_id.is_(None), Category.workspace_id == ws))
    )
    if cat is None:
        raise NotFound("Categoria não encontrada.")
    if cat.kind != "expense":
        raise InvalidInput("Orçamento só vale para categorias de despesa.")
    budget = await session.scalar(
        select(CategoryBudget).where(CategoryBudget.workspace_id == ws, CategoryBudget.category_id == category_id)
    )
    if budget is None:
        session.add(CategoryBudget(workspace_id=ws, category_id=category_id, amount=amount))
    else:
        budget.amount = amount
    await session.flush()


async def delete_budget(session: AsyncSession, ws: uuid.UUID, category_id: uuid.UUID) -> None:
    budget = await session.scalar(
        select(CategoryBudget).where(CategoryBudget.workspace_id == ws, CategoryBudget.category_id == category_id)
    )
    if budget is None:
        raise NotFound("Orçamento não encontrado.")
    await session.delete(budget)
    await session.flush()


# ------------------------------------------------------------ fora do padrão


async def anomalies(session: AsyncSession, ws: uuid.UUID, today: dt.date | None = None) -> list[Anomaly]:
    today = today or dt.date.today()
    month = first_of(today)
    avg, n = await _history(session, ws, month)
    if n < 2:  # pouca história: qualquer comparação seria ruído
        return []
    spent = await _by_category(session, ws, month, today)
    days = last_of(month).day
    cats = await _categories(session, set(spent))
    out = []
    for c, value in spent.items():
        cat = cats.get(c)
        base = avg.get(c, ZERO)
        if cat is None or cat.kind != "expense" or base <= 0:
            continue
        projected = q(value / today.day * days)
        name = cat.name
        if value > base * ABOVE_FACTOR and value - base >= MIN_DIFF:
            pct = int((value / base - 1) * 100)
            out.append(Anomaly(category=ref(cat), spent=q(value), average=base, projected=projected, kind="above",
                               text=f"{name} já está {pct}% acima da sua média do mês inteiro."))
        elif today.day >= 7 and projected > base * PACE_FACTOR and projected - base >= 2 * MIN_DIFF:
            out.append(Anomaly(category=ref(cat), spent=q(value), average=base, projected=projected, kind="pace",
                               text=f"No ritmo atual, {name} fecha o mês perto de {_brl(projected)}, "
                                    f"bem acima da média de {_brl(base)}."))
    out.sort(key=lambda a: a.spent - a.average, reverse=True)
    return out[:5]


# ------------------------------------------------------------ fechamento


def _brl(v: Decimal) -> str:
    s = f"{abs(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {s}"


async def month_close(session: AsyncSession, workspace: Workspace, month: dt.date) -> MonthCloseOut:
    ws = workspace.id
    end = last_of(month)
    base = [Transaction.workspace_id == ws, Transaction.deleted_at.is_(None)]
    income, expense, count = (
        await session.execute(
            select(func.sum(_income), func.sum(_spent), func.count())
            .where(*base, Transaction.date >= month, Transaction.date <= end)
        )
    ).one()
    income, expense = q(Decimal(income or 0)), q(Decimal(expense or 0))
    prev = add_months(month, -1)
    prev_expense = (await session.execute(
        select(func.sum(_spent), func.count()).where(*base, Transaction.date >= prev, Transaction.date < month)
    )).one()
    previous_expense = q(Decimal(prev_expense[0] or 0)) if prev_expense[1] else None

    spent = await _by_category(session, ws, month, end)
    avg, n = await _history(session, ws, month)
    cats = await _categories(session, set(spent) | set(avg))
    changes = []
    if n:
        for c in set(spent) | set(avg):
            if c is not None and c in cats and cats[c].kind != "expense":
                continue
            amount, a = q(spent.get(c, ZERO)), avg.get(c, ZERO)
            changes.append(CategoryChange(category=ref(cats.get(c)), amount=amount, average=a, diff=q(amount - a)))
    increases = sorted((x for x in changes if x.diff >= MIN_DIFF), key=lambda x: x.diff, reverse=True)[:3]
    decreases = sorted((x for x in changes if x.diff <= -MIN_DIFF), key=lambda x: x.diff)[:3]

    big = await session.scalars(
        select(Transaction)
        .where(*base, Transaction.date >= month, Transaction.date <= end, Transaction.kind == "expense",
               Transaction.installment_total.is_(None))
        .order_by(Transaction.amount)
        .limit(3)
    )
    big = list(big)
    big_cats = await _categories(session, {t.category_id for t in big})
    biggest = [
        BigExpense(id=t.id, date=t.date, description=t.description, amount=q(-t.amount),
                   category=ref(big_cats.get(t.category_id)))
        for t in big
    ]

    month_budgets = await budgets(session, ws, month, today=end + dt.timedelta(days=1))
    over = [b for b in month_budgets.budgets if b.status == "over"]
    kept = len(month_budgets.budgets) - len(over)

    rate = ((income - expense) / income).quantize(RATE) if income > 0 else None
    goal = workspace.savings_goal_pct
    met = (rate * 100 >= goal) if goal is not None and rate is not None else None
    name = MONTH_NAMES[month.month - 1]
    net = income - expense
    if not count:
        headline = f"Nenhum lançamento em {name}."
    elif income <= 0:
        headline = f"Em {name} você gastou {_brl(expense)}."
    elif net >= 0:
        headline = f"Em {name} sobraram {_brl(net)} ({int(rate * 100)}% do que entrou)."
    else:
        headline = f"Em {name} você gastou {_brl(-net)} a mais do que entrou."
    if met is True:
        headline += " Meta de economia cumprida."
    elif met is False:
        headline += f" Faltou para a meta de {br(goal)}%."

    return MonthCloseOut(
        month=month.strftime("%Y-%m"), income=income, expense=expense, net=q(net), savings_rate=rate,
        goal_pct=goal, met_goal=met, previous_expense=previous_expense, transactions=int(count or 0),
        increases=increases, decreases=decreases, biggest=biggest, budgets_kept=kept, budgets_over=over,
        headline=headline,
    )
