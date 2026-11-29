"""Calendário único de vencimentos: contas fixas, faturas do cartão (com parcelas já lançadas),
prestações de financiamento e DARF (ações e cripto).
"""

import calendar
import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.calendar.schemas import DueEvent
from app.modules.cards import service as cards
from app.modules.planning.models import RecurringBill

ZERO = Decimal("0")


def _month_bounds(month: dt.date) -> tuple[dt.date, dt.date]:
    start = month.replace(day=1)
    return start, start.replace(day=calendar.monthrange(start.year, start.month)[1])


def _clamp(year: int, month: int, day: int) -> dt.date:
    return dt.date(year, month, min(day, calendar.monthrange(year, month)[1]))


def _status(day: dt.date, today: dt.date, paid: bool = False) -> str:
    if paid:
        return "paid"
    return "past" if day < today else "due"


async def _bills(session: AsyncSession, ws: uuid.UUID, start: dt.date, end: dt.date, today: dt.date) -> list[DueEvent]:
    out = []
    for b in await session.scalars(select(RecurringBill).where(RecurringBill.workspace_id == ws,
                                                               RecurringBill.is_active.is_(True))):
        if b.start_month > end or (b.end_month and b.end_month < start):
            continue
        day = _clamp(start.year, start.month, b.day_of_month)
        out.append(DueEvent(key=f"bill:{b.id}:{day}", date=day, kind="bill", title=b.description, amount=b.amount,
                            status=_status(day, today), url="/planejamento?aba=contas"))
    return out


async def _cards(session: AsyncSession, ws: uuid.UUID, start: dt.date, end: dt.date, today: dt.date) -> list[DueEvent]:
    out = []
    for c in await cards.overview(session, ws, today):
        seen_months = set()
        for inv in c.invoices:
            if start <= inv.due <= end:
                seen_months.add(inv.due.strftime("%Y-%m"))
                out.append(DueEvent(
                    key=f"card:{c.account_id}:{inv.due}", date=inv.due, kind="card", title=f"Fatura {c.name}",
                    amount=inv.total, status="paid" if inv.status == "paid" else _status(inv.due, today),
                    estimated=inv.due_estimated, url="/cartoes",
                ))
        if not c.invoices:
            continue
        # Faturas que ainda vão fechar: parcelas já lançadas (+ o que foi lançado depois do último fechamento).
        last = max(i.closing for i in c.invoices)
        for k in range(1, 14):
            m = last.month - 1 + k
            closing = _clamp(last.year + m // 12, m % 12 + 1, last.day)
            due, estimated = cards.due_for(closing, c.due_day)
            if due > end:
                break
            if due < start or due.strftime("%Y-%m") in seen_months:
                continue
            installments = next((f.amount for f in c.future if f.month == closing.strftime("%Y-%m")), ZERO)
            amount = installments + (c.open_total if k == 1 else ZERO)
            if amount <= 0:
                continue
            out.append(DueEvent(
                key=f"card:{c.account_id}:{due}", date=due, kind="card", title=f"Fatura {c.name}", amount=amount,
                status=_status(due, today), estimated=True, url="/cartoes",
                note="Parcelas já lançadas" + (" e compras depois do último fechamento" if k == 1 else ""),
            ))
    return out


async def _financings(session: AsyncSession, ws: uuid.UUID, start: dt.date, end: dt.date,
                      today: dt.date) -> list[DueEvent]:
    from app.modules.financing import service as financing

    out = []
    for f in await financing._load_all(session, ws, active_only=True):
        evo = financing.evolve(f, today)
        for r in [*evo.history, *evo.projection]:
            if r.kind != "installment" or not (start <= r.due_date <= end):
                continue
            out.append(DueEvent(
                key=f"financing:{f.id}:{r.due_date}", date=r.due_date, kind="financing",
                title=f"Prestação {f.name}" + (f" ({r.number}ª)" if r.number else ""),
                amount=r.paid_amount or r.total, status=_status(r.due_date, today, r.status == "paid"),
                estimated=r.status != "paid", url="/planejamento?aba=financiamentos",
            ))
    return out


async def _darfs(session: AsyncSession, ws: uuid.UUID, start: dt.date, end: dt.date, today: dt.date) -> list[DueEvent]:
    from app.modules.crypto import service as crypto
    from app.modules.crypto.models import CryptoWallet
    from app.modules.stocks import engine
    from app.modules.stocks import service as stocks

    out = []
    trades = await stocks._trades(session, ws)
    if trades:
        _, sales = engine.positions([stocks._to_trade(t) for t in trades])
        for m in engine.monthly_tax(sales):
            due = stocks._due_date(m.month)
            if m.darf > 0 and start <= due <= end:
                out.append(DueEvent(key=f"darf-stocks:{m.month}", date=due, kind="darf",
                                    title=f"DARF 6015 (ações, {m.month[5:]}/{m.month[:4]})", amount=m.darf,
                                    status=_status(due, today), estimated=True, url="/investimentos?aba=ir"))
    if await session.scalar(select(CryptoWallet.id).where(CryptoWallet.workspace_id == ws).limit(1)):
        pf = await crypto.portfolio(session, ws)
        for m in pf.tax_months:
            if m.tax > 0 and m.due_date and start <= m.due_date <= end:
                out.append(DueEvent(key=f"darf-crypto:{m.month}", date=m.due_date, kind="darf",
                                    title=f"DARF 4600 (cripto, {m.month[5:]}/{m.month[:4]})", amount=m.tax,
                                    status=_status(m.due_date, today), estimated=True, url="/investimentos?aba=ir"))
    return out


async def events(session: AsyncSession, ws: uuid.UUID, start: dt.date, end: dt.date,
                 today: dt.date | None = None) -> list[DueEvent]:
    today = today or dt.date.today()
    out = [
        *await _bills(session, ws, start, end, today),
        *await _cards(session, ws, start, end, today),
        *await _financings(session, ws, start, end, today),
        *await _darfs(session, ws, start, end, today),
    ]
    out.sort(key=lambda e: (e.date, e.kind, e.title))
    return out


async def month(session: AsyncSession, ws: uuid.UUID, month: dt.date, today: dt.date | None = None) -> list[DueEvent]:
    start, end = _month_bounds(month)
    return await events(session, ws, start, end, today)
