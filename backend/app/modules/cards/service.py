"""Cartão de crédito visto por fatura.

- Cada fatura importada (lote de importação do cartão) vira uma fatura: período, fechamento
  (fim do período), valor (compras − estornos; pagamentos ficam de fora) e vencimento
  (dia informado na conta; sem ele, estimado em fechamento + 7 dias).
- Paga? Procura um "Pagamento de fatura" de valor parecido (±2% ou R$ 1) na conta corrente,
  entre 3 dias antes do fechamento e 10 dias depois do vencimento, ou o "pagamento recebido"
  dentro do próprio cartão no mês seguinte.
- Fatura aberta: lançamentos do cartão depois do último fechamento que ainda não vieram de um
  extrato (ex.: lançamento rápido).
- Limite: faturas não pagas + fatura aberta + parcelas futuras ocupam o limite.
"""

import calendar
import datetime as dt
import uuid
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.accounts.visibility import account_filter, in_scope
from app.modules.accounts.models import FinancialAccount
from app.modules.cards.schemas import CardOut, FutureMonth, InvoiceOut
from app.modules.categorization.normalizer import merchant_key
from app.modules.imports.models import ImportBatch
from app.modules.transactions.models import Transaction

ZERO = Decimal("0")
CENT = Decimal("0.01")
DEFAULT_DUE_DAYS = 7


def q(v: Decimal) -> Decimal:
    return v.quantize(CENT)


def _add_months(day: dt.date, n: int) -> dt.date:
    m = day.month - 1 + n
    y, m = day.year + m // 12, m % 12 + 1
    return dt.date(y, m, min(day.day, calendar.monthrange(y, m)[1]))


def due_for(closing: dt.date, due_day: int | None) -> tuple[dt.date, bool]:
    """(vencimento, estimado?)."""
    if not due_day:
        return closing + dt.timedelta(days=DEFAULT_DUE_DAYS), True
    for k in (0, 1):
        month = _add_months(closing.replace(day=1), k)
        day = month.replace(day=min(due_day, calendar.monthrange(month.year, month.month)[1]))
        if day > closing:
            return day, False
    return closing + dt.timedelta(days=DEFAULT_DUE_DAYS), True


def _estimated_closing(due_day: int | None, payments: list[Transaction], today: dt.date) -> dt.date:
    """Fechamento mais recente quando não há fatura importada (só Open Finance).

    Com dia de vencimento: fecha ~7 dias antes. Sem ele: o último pagamento lançado no cartão
    (ou 30 dias atrás), para a "fatura aberta" não acumular compras de meses passados.
    """
    if due_day:
        for k in (0, -1, -2):
            month = _add_months(today.replace(day=1), k)
            due = month.replace(day=min(due_day, calendar.monthrange(month.year, month.month)[1]))
            closing = due - dt.timedelta(days=7)
            if closing < today:
                return closing
    recent = [p.date for p in payments if p.date <= today]
    return max(recent) if recent else today - dt.timedelta(days=30)


def _close(a: Decimal, b: Decimal) -> bool:
    return abs(a - b) <= max(Decimal("1"), b * Decimal("0.02"))


def _future(txs: list[Transaction], after: dt.date) -> dict[str, Decimal]:
    latest: dict[tuple, Transaction] = {}
    for t in txs:
        if t.installment_no and t.installment_total and t.kind == "expense":
            key = (merchant_key(t.description), t.installment_total, t.amount)
            cur = latest.get(key)
            if cur is None or t.installment_no > cur.installment_no:
                latest[key] = t
    out: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for t in latest.values():
        base = t.date.replace(day=1)
        for k in range(1, t.installment_total - t.installment_no + 1):
            month = _add_months(base, k)
            if month > after.replace(day=1):
                out[month.strftime("%Y-%m")] += -t.amount
    return out


async def overview(session: AsyncSession, workspace_id: uuid.UUID, today: dt.date | None = None) -> list[CardOut]:
    today = today or dt.date.today()
    cards = list(await session.scalars(
        select(FinancialAccount).where(account_filter(workspace_id),
                                       FinancialAccount.type == "credit_card",
                                       FinancialAccount.archived_at.is_(None))
        .order_by(FinancialAccount.created_at)
    ))
    if not cards:
        return []
    # Pagamentos de fatura feitos pelas contas correntes do espaço (valor negativo).
    payments = list(await session.scalars(
        select(Transaction).join(FinancialAccount, FinancialAccount.id == Transaction.account_id)
        .where(in_scope(workspace_id), Transaction.deleted_at.is_(None),
               Transaction.kind == "card_payment", FinancialAccount.type != "credit_card")
        .order_by(Transaction.date)
    ))
    used_payments: set[uuid.UUID] = set()
    out = []
    for card in cards:
        batches = [b for b in await session.scalars(
            # Sincronizações do Open Finance não são faturas: os lançamentos delas entram como fatura aberta.
            select(ImportBatch).where(ImportBatch.account_id == card.id, ImportBatch.reverted_at.is_(None),
                                      ImportBatch.period_end.is_not(None), ImportBatch.file_format != "pluggy")
            .order_by(ImportBatch.period_end)
        )]
        txs = list(await session.scalars(
            select(Transaction).where(Transaction.account_id == card.id, Transaction.deleted_at.is_(None))
        ))
        by_batch: dict[uuid.UUID, list[Transaction]] = defaultdict(list)
        for t in txs:
            if t.import_batch_id:
                by_batch[t.import_batch_id].append(t)
        in_card_payments = [t for t in txs if t.kind == "card_payment" and t.amount > 0]

        invoices: list[InvoiceOut] = []
        unpaid_closed = ZERO
        for b in batches:
            items = [t for t in by_batch.get(b.id, []) if t.kind in ("expense", "refund", "fund")]
            if not items:
                continue
            total = q(-sum((t.amount for t in items), ZERO))
            due, estimated = due_for(b.period_end, card.card_due_day)
            paid_on = None
            for p in payments:
                if p.id in used_payments:
                    continue
                if b.period_end - dt.timedelta(days=3) <= p.date <= due + dt.timedelta(days=10) and _close(-p.amount, total):
                    used_payments.add(p.id)
                    paid_on = p.date
                    break
            if paid_on is None:
                nxt = _add_months(b.period_end, 1) + dt.timedelta(days=10)
                hit = next((p for p in in_card_payments if p.id not in used_payments
                            and b.period_end < p.date <= nxt and _close(p.amount, total)), None)
                if hit:
                    used_payments.add(hit.id)
                    paid_on = hit.date
            status = "paid" if paid_on else ("overdue" if today > due else "open")
            if status != "paid":
                unpaid_closed += total
            invoices.append(InvoiceOut(
                closing=b.period_end, period_start=b.period_start, due=due, due_estimated=estimated, total=total,
                purchases=len(items), status=status, paid_on=paid_on,
                installments=q(-sum((t.amount for t in items if t.installment_total), ZERO)),
            ))

        last_closing = batches[-1].period_end if batches else None
        if last_closing is None and any(t.import_batch_id for t in txs):
            last_closing = _estimated_closing(card.card_due_day, in_card_payments, today)
        invoice_batches = {b.id for b in batches}
        open_items = [t for t in txs if t.kind in ("expense", "refund", "fund")
                      and t.import_batch_id not in invoice_batches
                      and (last_closing is None or t.date > last_closing)]
        current = q(-sum((t.amount for t in open_items), ZERO))
        future = _future(txs, last_closing or today)
        future_total = q(sum(future.values(), ZERO))
        used = q(unpaid_closed + current + future_total)
        limit = card.card_limit
        out.append(CardOut(
            account_id=card.id, name=card.name, institution=card.institution, limit=limit, due_day=card.card_due_day,
            invoices=list(reversed(invoices))[:12],
            open_total=current, open_count=len(open_items),
            next_closing=_add_months(last_closing, 1) if last_closing else None,
            future=[FutureMonth(month=k, amount=q(v)) for k, v in sorted(future.items())][:24],
            future_total=future_total, used=used,
            available=q(limit - used) if limit is not None else None,
            future_share=(future_total / limit).quantize(Decimal("0.0001")) if limit else None,
        ))
    return out
