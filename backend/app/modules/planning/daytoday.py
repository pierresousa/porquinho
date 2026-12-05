"""Gastos do dia a dia: o que sobra das despesas depois de tirar o que a projeção já conta à parte.

    dia a dia = média das despesas dos últimos meses completos
                − parcelas de compras (lançamentos marcados como parcela x/y)
                − contas fixas cadastradas (valor do próximo mês)
                − prestações de financiamentos (valor do próximo mês)

Contas fixas e prestações são subtraídas pelo valor cadastrado, sem procurar o lançamento
no extrato: a data, o valor e a descrição costumam variar de um mês para o outro.
Pagamentos de fatura, transferências entre contas e aportes vinculados à reserva não
contam como despesa.
"""

import datetime as dt
import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import TIMESTAMP, case, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.accounts.visibility import in_scope
from app.modules.salary.service import BASELINE_MONTHS, add_months, first_of_month, q
from app.modules.transactions.models import Transaction

ZERO = Decimal("0")


@dataclass
class DayToDay:
    months_used: int = 0
    total: Decimal = ZERO  # média de todas as despesas
    installments: Decimal = ZERO
    bills: Decimal = ZERO
    financing: Decimal = ZERO
    day_to_day: Decimal = ZERO


async def estimate(
    session: AsyncSession, workspace_id: uuid.UUID, today: dt.date, bills: Decimal, financing: Decimal
) -> DayToDay:
    start = add_months(first_of_month(today), -BASELINE_MONTHS)
    end = first_of_month(today) - dt.timedelta(days=1)
    month_col = func.date_trunc("month", cast(Transaction.date, TIMESTAMP))
    spent = -Transaction.amount
    rows = (
        await session.execute(
            select(
                month_col,
                func.sum(spent),
                func.sum(case((Transaction.installment_total.is_not(None), spent), else_=0)),
            )
            .where(
                in_scope(workspace_id),
                Transaction.deleted_at.is_(None),
                Transaction.kind.in_(["expense", "refund"]),
                Transaction.envelope_id.is_(None),  # guardar na caixinha entra na projeção à parte
                Transaction.date >= start,
                Transaction.date <= end,
            )
            .group_by(month_col)
        )
    ).all()
    out = DayToDay(months_used=len(rows), bills=q(bills), financing=q(financing))
    if not rows:
        return out
    n = Decimal(len(rows))
    out.total = q(sum((Decimal(t or 0) for _, t, _ in rows), ZERO) / n)
    out.installments = q(sum((Decimal(i or 0) for _, _, i in rows), ZERO) / n)
    out.day_to_day = q(max(ZERO, out.total - out.installments - out.bills - out.financing))
    return out
