"""Promessas de salário e simulador de impacto de compras.

Projeção mês a mês (a partir do mês atual):

    sobra = renda prometida − gasto típico − parcelas já assumidas − compra

- **renda prometida**: soma das promessas ativas no mês;
- **gasto típico**: média mensal de despesas (menos estornos) dos últimos meses
  completos, *sem* parcelas — elas entram separadas, mês a mês;
- **parcelas já assumidas**: projetadas a partir da última parcela importada de
  cada compra parcelada (ex.: 8/12 em outubro → 4 parcelas de nov a fev);
- **compra**: à vista no mês do pagamento ou parcelada (tabela Price se houver juros).
"""

import datetime as dt
import uuid
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import TIMESTAMP, case, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.accounts.visibility import in_scope
from app.core.deps import WorkspaceContext
from app.modules.categories.models import Category
from app.modules.categorization.normalizer import merchant_key
from app.modules.salary.models import SalaryPromise
from app.modules.salary.schemas import (
    Baseline,
    MonthProjection,
    PromiseIn,
    PromiseUpdate,
    SimulationIn,
    SimulationOut,
)
from app.modules.transactions.models import Transaction
from app.shared.errors import InvalidInput, NotFound

CENT = Decimal("0.01")
RATE = Decimal("0.0001")
ZERO = Decimal("0.00")
BASELINE_MONTHS = 3


def q(value: Decimal) -> Decimal:
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def first_of_month(day: dt.date) -> dt.date:
    return day.replace(day=1)


def add_months(day: dt.date, months: int) -> dt.date:
    index = day.year * 12 + day.month - 1 + months
    return dt.date(index // 12, index % 12 + 1, 1)


def months_between(start: dt.date, end: dt.date) -> int:
    return (end.year - start.year) * 12 + end.month - start.month


def month_key(day: dt.date) -> str:
    return day.strftime("%Y-%m")


# ------------------------------------------------------------- promessas


async def _income_category(session: AsyncSession, workspace_id: uuid.UUID, category_id: uuid.UUID | None):
    if category_id is None:
        return None
    category = await session.scalar(
        select(Category).where(
            Category.id == category_id,
            or_(Category.workspace_id == workspace_id, Category.workspace_id.is_(None)),
        )
    )
    if category is None:
        raise NotFound("Categoria não encontrada.")
    if category.kind != "income":
        raise InvalidInput("Use uma categoria de ganho (ex.: Salário, PLR).")
    return category


async def list_promises(session: AsyncSession, workspace_id: uuid.UUID) -> list[tuple[SalaryPromise, Category | None]]:
    rows = await session.execute(
        select(SalaryPromise, Category)
        .outerjoin(Category, Category.id == SalaryPromise.category_id)
        .where(SalaryPromise.workspace_id == workspace_id)
        .order_by(SalaryPromise.is_active.desc(), SalaryPromise.day_of_month, SalaryPromise.description)
    )
    return [(p, c) for p, c in rows]


async def get_promise(session: AsyncSession, workspace_id: uuid.UUID, promise_id: uuid.UUID) -> SalaryPromise:
    promise = await session.scalar(
        select(SalaryPromise).where(SalaryPromise.id == promise_id, SalaryPromise.workspace_id == workspace_id)
    )
    if promise is None:
        raise NotFound("Promessa não encontrada.")
    return promise


async def create_promise(session: AsyncSession, ctx: WorkspaceContext, data: PromiseIn) -> tuple[SalaryPromise, Category | None]:
    category = await _income_category(session, ctx.workspace.id, data.category_id)
    promise = SalaryPromise(
        workspace_id=ctx.workspace.id,
        created_by=ctx.user.id,
        description=data.description,
        amount=data.amount,
        day_of_month=data.day_of_month,
        category_id=data.category_id,
        start_month=data.start_month or first_of_month(dt.date.today()),
        end_month=data.end_month,
        is_active=True,
    )
    session.add(promise)
    await session.flush()
    return promise, category


async def update_promise(
    session: AsyncSession, workspace_id: uuid.UUID, promise: SalaryPromise, data: PromiseUpdate
) -> tuple[SalaryPromise, Category | None]:
    changes = data.model_dump(exclude_unset=True)
    for required in ("description", "amount", "day_of_month", "start_month", "is_active"):
        if required in changes and changes[required] is None:
            raise InvalidInput("Preencha todos os campos obrigatórios.")
    category = await _income_category(
        session, workspace_id, changes["category_id"] if "category_id" in changes else promise.category_id
    )
    for field, value in changes.items():
        setattr(promise, field, value)
    if promise.end_month and promise.end_month < promise.start_month:
        raise InvalidInput("O mês final não pode ser antes do inicial.")
    await session.flush()
    return promise, category


async def delete_promise(session: AsyncSession, promise: SalaryPromise) -> None:
    await session.delete(promise)
    await session.flush()


def promised_income(promises: list[SalaryPromise], month: dt.date) -> Decimal:
    return q(sum((p.amount for p in promises if p.applies_to(month)), ZERO))


async def active_promises(session: AsyncSession, workspace_id: uuid.UUID) -> list[SalaryPromise]:
    return list(
        await session.scalars(
            select(SalaryPromise).where(SalaryPromise.workspace_id == workspace_id, SalaryPromise.is_active.is_(True))
        )
    )


# --------------------------------------------------------- linha de base


async def average_expense(
    session: AsyncSession,
    workspace_id: uuid.UUID,
    today: dt.date,
    months: int = BASELINE_MONTHS,
    include_installments: bool = False,
) -> tuple[Decimal, int]:
    """Média mensal de despesas nos últimos ``months`` meses completos.

    Por padrão exclui parcelas (o simulador as projeta à parte); a reserva de
    emergência usa ``include_installments=True`` para medir o gasto real.
    Usa só os meses que têm lançamentos (quem começou agora não tem a média diluída)."""
    start = add_months(first_of_month(today), -months)
    end = first_of_month(today) - dt.timedelta(days=1)
    month_col = func.date_trunc("month", cast(Transaction.date, TIMESTAMP))
    is_spending = Transaction.kind.in_(["expense", "refund"]) & Transaction.envelope_id.is_(None)
    if not include_installments:
        is_spending = is_spending & Transaction.installment_total.is_(None)
    spent = case((is_spending, -Transaction.amount), else_=0)
    rows = await session.execute(
        select(month_col, func.sum(spent), func.count())
        .where(
            in_scope(workspace_id),
            Transaction.deleted_at.is_(None),
            Transaction.date >= start,
            Transaction.date <= end,
        )
        .group_by(month_col)
    )
    totals = [Decimal(total or 0) for _, total, count in rows if count]
    if not totals:
        return ZERO, 0
    return q(sum(totals, ZERO) / len(totals)), len(totals)


async def committed_installments(
    session: AsyncSession, workspace_id: uuid.UUID, from_month: dt.date
) -> dict[str, Decimal]:
    """Parcelas futuras de compras já feitas, por mês (YYYY-MM)."""
    rows = await session.scalars(
        select(Transaction).where(
            in_scope(workspace_id),
            Transaction.deleted_at.is_(None),
            Transaction.kind == "expense",
            Transaction.installment_no.is_not(None),
            Transaction.installment_total.is_not(None),
        )
    )
    latest: dict[tuple, Transaction] = {}
    for tx in rows:
        series = (tx.account_id, merchant_key(tx.description), tx.installment_total, tx.amount)
        current = latest.get(series)
        if current is None or tx.installment_no > current.installment_no:
            latest[series] = tx

    committed: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for tx in latest.values():
        remaining = tx.installment_total - tx.installment_no
        base = first_of_month(tx.date)
        for k in range(1, remaining + 1):
            month = add_months(base, k)
            if month >= from_month:
                committed[month_key(month)] += -tx.amount
    return dict(committed)


def installment_plan(total: Decimal, n: int, monthly_interest_pct: Decimal) -> tuple[Decimal, Decimal]:
    """Valor da parcela e total pago. Com juros, usa a tabela Price."""
    if n <= 1:
        return q(total), q(total)
    i = monthly_interest_pct / 100
    if i == 0:
        value = q(total / n)
    else:
        value = q(total * i / (1 - (1 + i) ** -n))
    return value, q(value * n)


# -------------------------------------------------------------- simulação


def _brl(value: Decimal) -> str:
    text = f"{abs(value):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{'-' if value < 0 else ''}R$ {text}"


async def simulate(
    session: AsyncSession, ctx: WorkspaceContext, data: SimulationIn, today: dt.date | None = None
) -> SimulationOut:
    today = today or dt.date.today()
    current = first_of_month(today)
    cash = data.mode == "cash"
    first_due = data.first_due_month or (current if cash else add_months(current, 1))
    if first_due < current:
        raise InvalidInput("O primeiro pagamento não pode ser num mês passado.")
    if months_between(current, first_due) >= data.horizon_months:
        raise InvalidInput("O primeiro pagamento está fora do horizonte da simulação.")

    workspace_id = ctx.workspace.id
    promises = await active_promises(session, workspace_id)
    avg, months_used = await average_expense(session, workspace_id, today)
    committed = await committed_installments(session, workspace_id, current)
    value, total_paid = installment_plan(data.total_amount, data.installments, data.monthly_interest_pct)
    goal = ctx.workspace.savings_goal_pct

    months: list[MonthProjection] = []
    balance = data.current_balance if cash else None
    for k in range(data.horizon_months):
        month = add_months(current, k)
        income = promised_income(promises, month)
        commitment = q(committed.get(month_key(month), ZERO))
        if cash:
            purchase = q(data.total_amount) if month == first_due else ZERO
        else:
            index = months_between(first_due, month)
            purchase = value if 0 <= index < data.installments else ZERO
        free = q(income - avg - commitment - purchase)
        rate = (free / income).quantize(RATE) if income > 0 else None
        meets = (rate * 100 >= goal) if goal is not None and rate is not None else None
        if balance is not None:
            balance = q(balance + free)
        months.append(
            MonthProjection(
                month=month_key(month),
                income=income,
                baseline_expense=avg,
                committed=commitment,
                purchase=purchase,
                free=free,
                savings_rate=rate,
                meets_goal=meets,
                balance=balance,
            )
        )

    paying = [m for m in months if m.purchase > 0]
    below_goal = sum(1 for m in paying if m.meets_goal is False)
    if cash:
        negatives = [m for m in months if m.balance is not None and m.balance < 0]
    else:
        negatives = [m for m in paying if m.free < 0]
    min_free = min((m.free for m in months), default=ZERO)
    balance_after = q(data.current_balance - data.total_amount) if cash else None

    if all(m.income == 0 for m in months):
        verdict = "no_income"
        text = "Cadastre suas promessas de salário para o simulador saber quanto você vai receber."
    elif negatives:
        verdict = "risky"
        when = negatives[0].month
        text = (
            f"Arriscada: seu saldo projetado fica negativo a partir de {when}."
            if cash
            else f"Arriscada: em {len(negatives)} mês(es) as despesas passam da renda (a partir de {when})."
        )
    elif cash and balance_after is not None and balance_after < avg:
        verdict = "tight"
        text = (
            f"Apertada: depois de pagar sobram {_brl(balance_after)}, menos que um mês do seu gasto típico "
            f"({_brl(avg)})."
        )
    elif not cash and below_goal:
        verdict = "tight"
        text = f"Apertada: cabe no orçamento, mas você não cumpre a meta de economia em {below_goal} mês(es)."
    else:
        verdict = "comfortable"
        text = (
            "Tranquila: cabe no orçamento"
            + (" e mantém a meta de economia." if goal is not None and not cash else ".")
        )

    return SimulationOut(
        description=data.description,
        mode=data.mode,
        total_amount=q(data.total_amount),
        installments=data.installments,
        installment_value=value,
        total_paid=total_paid,
        interest_paid=q(total_paid - data.total_amount),
        baseline=Baseline(
            average_expense=avg,
            months_used=months_used,
            promised_income_now=promised_income(promises, current),
            committed_next_month=q(committed.get(month_key(add_months(current, 1)), ZERO)),
            goal_pct=goal,
        ),
        months=months,
        verdict=verdict,
        verdict_text=text,
        months_below_goal=below_goal,
        months_negative=len(negatives),
        min_free=min_free,
        first_negative_month=negatives[0].month if negatives else None,
        balance_after_purchase=balance_after,
    )
