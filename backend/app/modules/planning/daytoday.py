"""Gastos do dia a dia: o que sobra das despesas depois de tirar o que já é previsto à parte.

Nos últimos meses completos, parte das despesas são lançamentos que a projeção já conta
separadamente. Em vez de subtrair valores "de cabeça", cada um é procurado nos extratos e
só sai da média se for encontrado:

- parcelas de compras ("Parcela 3/10" do cartão), que a projeção traz como parcelas assumidas;
- contas fixas cadastradas: lançamento do mês com valor parecido (±15%), perto do dia de
  vencimento (±7 dias) e, se a conta tiver categoria, na mesma categoria;
- prestações de financiamentos: lançamento com valor parecido (±8%) perto do vencimento
  (±10 dias) da prestação daquele mês.

Pagamentos de fatura, transferências entre contas e aportes vinculados à reserva já não
contam como despesa. O resultado é a média do que sobrou: o gasto que de fato varia.
"""

import datetime as dt
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.financing import service as financing_service
from app.modules.planning.models import RecurringBill
from app.modules.salary.service import BASELINE_MONTHS, add_months, first_of_month, month_key, q
from app.modules.transactions.models import Transaction

ZERO = Decimal("0")
BILL_TOLERANCE = Decimal("0.15")
BILL_DAYS = 7
FIN_TOLERANCE = Decimal("0.08")
FIN_DAYS = 10


@dataclass
class Spend:
    id: uuid.UUID
    date: dt.date
    value: Decimal  # positivo = gasto
    category_id: uuid.UUID | None
    installment: bool


@dataclass
class DayToDay:
    months_used: int = 0
    total: Decimal = ZERO  # média de todas as despesas
    installments: Decimal = ZERO
    bills: Decimal = ZERO
    financing: Decimal = ZERO
    day_to_day: Decimal = ZERO
    bills_found: list[str] = field(default_factory=list)
    bills_missing: list[str] = field(default_factory=list)
    financing_found: list[str] = field(default_factory=list)
    financing_missing: list[str] = field(default_factory=list)


def _close(value: Decimal, target: Decimal, tolerance: Decimal) -> bool:
    return target > 0 and abs(value - target) <= target * tolerance


def _due(month: dt.date, day: int) -> dt.date:
    last = (add_months(month, 1) - dt.timedelta(days=1)).day
    return month.replace(day=min(day, last))


def _take(pool: list[Spend], used: set[uuid.UUID], target: Decimal, due: dt.date, tolerance: Decimal, days: int,
          category_id: uuid.UUID | None = None) -> Spend | None:
    """O lançamento mais próximo do vencimento que bate em valor (e categoria, se houver)."""
    candidates = [
        s for s in pool
        if s.id not in used and not s.installment and abs((s.date - due).days) <= days
        and _close(s.value, target, tolerance) and (category_id is None or s.category_id == category_id)
    ]
    if not candidates:
        return None
    best = min(candidates, key=lambda s: (abs((s.date - due).days), abs(s.value - target)))
    used.add(best.id)
    return best


async def estimate(session: AsyncSession, workspace_id: uuid.UUID, today: dt.date) -> DayToDay:
    start = add_months(first_of_month(today), -BASELINE_MONTHS)
    end = first_of_month(today) - dt.timedelta(days=1)
    rows = await session.scalars(
        select(Transaction).where(
            Transaction.workspace_id == workspace_id,
            Transaction.deleted_at.is_(None),
            Transaction.kind.in_(["expense", "refund"]),
            Transaction.date >= start - dt.timedelta(days=FIN_DAYS),
            Transaction.date <= end + dt.timedelta(days=FIN_DAYS),
        )
    )
    spends = [
        Spend(t.id, t.date, -t.amount, t.category_id, t.installment_total is not None) for t in rows
    ]
    by_month: dict[str, list[Spend]] = defaultdict(list)
    for s in spends:
        if start <= s.date <= end:
            by_month[month_key(s.date)].append(s)
    months = sorted(by_month)
    out = DayToDay(months_used=len(months))
    if not months:
        return out

    bills = list(await session.scalars(select(RecurringBill).where(RecurringBill.workspace_id == workspace_id)))
    financings = await financing_service._load_all(session, workspace_id)
    schedules = []
    for f in financings:
        evo = financing_service.evolve(f, today)
        schedules.append((f.name, [r for r in [*evo.history, *evo.projection] if r.kind == "installment"]))

    used: set[uuid.UUID] = set()
    found_bills, found_fin = set(), set()
    sums = defaultdict(lambda: ZERO)
    for key in months:
        month = dt.date(int(key[:4]), int(key[5:7]), 1)
        pool = spends  # prestações podem cair uns dias antes/depois da virada do mês
        in_month = by_month[key]
        sums["total"] += sum((s.value for s in in_month), ZERO)
        sums["installments"] += sum((s.value for s in in_month if s.installment), ZERO)
        for name, rows_ in schedules:
            for r in rows_:
                if first_of_month(r.due_date) != month:
                    continue
                hit = _take(pool, used, r.paid_amount or r.total, r.paid_on or r.due_date, FIN_TOLERANCE, FIN_DAYS)
                if hit:
                    found_fin.add(name)
                    if start <= hit.date <= end:  # só sai da média o que está dentro dela
                        sums["financing"] += hit.value
        for b in bills:
            # Conta cadastrada agora também vale para o passado: o que importa é achar o lançamento.
            if not b.is_active or (b.end_month is not None and month > b.end_month):
                continue
            hit = _take(in_month, used, b.amount, _due(month, b.day_of_month), BILL_TOLERANCE, BILL_DAYS, b.category_id)
            if hit:
                found_bills.add(b.description)
                sums["bills"] += hit.value

    n = Decimal(len(months))
    out.total = q(sums["total"] / n)
    out.installments = q(sums["installments"] / n)
    out.bills = q(sums["bills"] / n)
    out.financing = q(sums["financing"] / n)
    out.day_to_day = q(max(ZERO, out.total - out.installments - out.bills - out.financing))
    active_bills = [b.description for b in bills if b.is_active]
    out.bills_found = sorted(found_bills)
    out.bills_missing = sorted(set(active_bills) - found_bills)
    active_fin = [f.name for f in financings if f.is_active]
    out.financing_found = sorted(found_fin)
    out.financing_missing = sorted(set(active_fin) - found_fin)
    return out
