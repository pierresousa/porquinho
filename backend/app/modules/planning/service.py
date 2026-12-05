"""Contas fixas e projeção de ganhos e gastos dos próximos meses.

Para cada mês futuro:

    ganhos   = promessas de salário do mês (ou, sem promessas, a média dos últimos meses)
    despesas = contas fixas + parcelas já assumidas + prestações de financiamentos
               + gastos do dia a dia

"Gastos do dia a dia" = média das despesas dos últimos meses completos menos parcelas,
contas fixas e prestações de financiamentos, que a projeção já conta à parte (ver
``daytoday``). A pessoa pode trocar a estimativa por um valor fixo.
"""

import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import TIMESTAMP, case, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.accounts.visibility import in_scope
from app.core.deps import WorkspaceContext
from app.modules.categories.models import Category
from app.modules.financing.service import monthly_payments
from app.modules.planning.models import RecurringBill
from app.modules.planning import daytoday
from app.modules.planning.schemas import (
    DayToDayOut,
    BillIn,
    BillUpdate,
    ProjectionBaseline,
    ProjectionMonth,
    ProjectionOut,
)
from app.modules.salary.service import (
    BASELINE_MONTHS,
    active_promises,
    add_months,
    average_expense,
    committed_installments,
    first_of_month,
    month_key,
    promised_income,
    q,
)
from app.modules.transactions.models import Transaction
from app.shared.errors import InvalidInput, NotFound

ZERO = Decimal("0.00")
RATE = Decimal("0.0001")


# --------------------------------------------------------------- contas fixas


async def _expense_category(session: AsyncSession, workspace_id: uuid.UUID, category_id: uuid.UUID | None):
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
    if category.kind != "expense":
        raise InvalidInput("Use uma categoria de despesa (ex.: Moradia, Contas da casa).")
    return category


async def list_bills(session: AsyncSession, workspace_id: uuid.UUID) -> list[tuple[RecurringBill, Category | None]]:
    rows = await session.execute(
        select(RecurringBill, Category)
        .outerjoin(Category, Category.id == RecurringBill.category_id)
        .where(RecurringBill.workspace_id == workspace_id)
        .order_by(RecurringBill.is_active.desc(), RecurringBill.day_of_month, RecurringBill.description)
    )
    return [(b, c) for b, c in rows]


async def get_bill(session: AsyncSession, workspace_id: uuid.UUID, bill_id: uuid.UUID) -> RecurringBill:
    bill = await session.scalar(
        select(RecurringBill).where(RecurringBill.id == bill_id, RecurringBill.workspace_id == workspace_id)
    )
    if bill is None:
        raise NotFound("Conta fixa não encontrada.")
    return bill


async def create_bill(session: AsyncSession, ctx: WorkspaceContext, data: BillIn):
    category = await _expense_category(session, ctx.workspace.id, data.category_id)
    bill = RecurringBill(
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
    session.add(bill)
    await session.flush()
    return bill, category


async def update_bill(session: AsyncSession, workspace_id: uuid.UUID, bill: RecurringBill, data: BillUpdate):
    changes = data.model_dump(exclude_unset=True)
    for required in ("description", "amount", "day_of_month", "start_month", "is_active"):
        if required in changes and changes[required] is None:
            raise InvalidInput("Preencha todos os campos obrigatórios.")
    category = await _expense_category(
        session, workspace_id, changes["category_id"] if "category_id" in changes else bill.category_id
    )
    for field, value in changes.items():
        setattr(bill, field, value)
    if bill.end_month and bill.end_month < bill.start_month:
        raise InvalidInput("O mês final não pode ser antes do inicial.")
    await session.flush()
    return bill, category


async def delete_bill(session: AsyncSession, bill: RecurringBill) -> None:
    await session.delete(bill)
    await session.flush()


# ------------------------------------------------------------------ projeção


async def average_income(session: AsyncSession, workspace_id: uuid.UUID, today: dt.date) -> Decimal:
    start = add_months(first_of_month(today), -BASELINE_MONTHS)
    end = first_of_month(today) - dt.timedelta(days=1)
    month_col = func.date_trunc("month", cast(Transaction.date, TIMESTAMP))
    income = case((Transaction.kind == "income", Transaction.amount), else_=0)
    rows = await session.execute(
        select(month_col, func.sum(income))
        .where(
            in_scope(workspace_id),
            Transaction.deleted_at.is_(None),
            Transaction.date >= start,
            Transaction.date <= end,
        )
        .group_by(month_col)
    )
    totals = [Decimal(v or 0) for _, v in rows]
    return q(sum(totals, ZERO) / len(totals)) if totals else ZERO


async def projection(
    session: AsyncSession,
    ctx: WorkspaceContext,
    months: int = 12,
    variable_override: Decimal | None = None,
    today: dt.date | None = None,
) -> ProjectionOut:
    today = today or dt.date.today()
    workspace_id = ctx.workspace.id
    start = add_months(first_of_month(today), 1)

    promises = await active_promises(session, workspace_id)
    bills = [b for b, _ in await list_bills(session, workspace_id) if b.is_active]
    committed = await committed_installments(session, workspace_id, start)
    financing = await monthly_payments(session, workspace_id, today)
    avg_expense, months_used = await average_expense(session, workspace_id, today)
    avg_income = await average_income(session, workspace_id, today)
    goal = ctx.workspace.savings_goal_pct
    from app.modules.envelopes.models import Envelope

    envelopes_monthly = q(sum((e.monthly_amount or ZERO for e in await session.scalars(
        select(Envelope).where(Envelope.workspace_id == workspace_id, Envelope.archived_at.is_(None)))), ZERO))

    bills_first = q(sum((b.amount for b in bills if b.applies_to(start)), ZERO))
    financing_first = q(financing.get(month_key(start), ZERO))
    breakdown = await daytoday.estimate(session, workspace_id, today, bills_first, financing_first)
    months_used = breakdown.months_used
    if variable_override is not None:
        variable, source = q(variable_override), "manual"
    else:
        variable, source = breakdown.day_to_day, "auto"

    rows: list[ProjectionMonth] = []
    cumulative = ZERO
    for k in range(months):
        month = add_months(start, k)
        key = month_key(month)
        promised = promised_income(promises, month)
        if promised > 0:
            income, income_source = promised, "promises"
        elif avg_income > 0:
            income, income_source = avg_income, "average"
        else:
            income, income_source = ZERO, "none"
        bill_total = q(sum((b.amount for b in bills if b.applies_to(month)), ZERO))
        inst = q(committed.get(key, ZERO))
        fin = q(financing.get(key, ZERO))
        expense = q(bill_total + inst + fin + variable + envelopes_monthly)
        net = q(income - expense)
        cumulative = q(cumulative + net)
        rate = (net / income).quantize(RATE) if income > 0 else None
        rows.append(
            ProjectionMonth(
                month=key,
                income=income,
                income_source=income_source,
                bills=bill_total,
                installments=inst,
                financing=fin,
                variable=variable,
                envelopes=envelopes_monthly,
                expense=expense,
                net=net,
                cumulative=cumulative,
                savings_rate=rate,
                meets_goal=(rate * 100 >= goal) if goal is not None and rate is not None else None,
            )
        )

    negative = next((r.month for r in rows if r.net < 0), None)
    return ProjectionOut(
        baseline=ProjectionBaseline(
            average_expense=avg_expense,
            average_income=avg_income,
            months_used=months_used,
            bills_monthly=bills_first,
            financing_monthly=financing_first,
            envelopes_monthly=envelopes_monthly,
            variable_estimate=variable,
            variable_source=source,
            goal_pct=goal,
            day_to_day=DayToDayOut(**{k: v for k, v in vars(breakdown).items() if k != "months_used"}) if months_used else None,
        ),
        months=rows,
        total_income=q(sum((r.income for r in rows), ZERO)),
        total_expense=q(sum((r.expense for r in rows), ZERO)),
        total_net=q(sum((r.net for r in rows), ZERO)),
        first_negative_month=negative,
    )
