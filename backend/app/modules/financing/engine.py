"""Cálculo da evolução de um financiamento (Price ou SAC), puro e sem banco de dados.

Modelo mês a mês (igual ao que o Sicoob mostra no extrato):

    correção  = saldo × índice do mês (TR; 0 se não houver)
    juros     = (saldo + correção) × taxa mensal
    amortização:
        Price → parcela Price do saldo pelo prazo restante − saldo × taxa mensal
        SAC   → saldo ÷ prazo restante
    prestação = amortização + juros + correção + seguros/taxas
    saldo     = saldo − amortização          (a correção é paga junto na prestação)

A taxa mensal é a nominal anual ÷ 12, como nos contratos do SFH.
Amortização extraordinária abate o saldo e reduz o prazo (mantendo a parcela) ou a
parcela (mantendo o prazo).
"""

import datetime as dt
import math
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
ZERO = Decimal("0")
MAX_MONTHS = 600


def q(value: Decimal) -> Decimal:
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def monthly_rate(annual_pct: Decimal) -> Decimal:
    return Decimal(annual_pct) / Decimal(1200)


def price_payment(balance: Decimal, rate: Decimal, n: int) -> Decimal:
    if n <= 0:
        return balance
    if rate == 0:
        return balance / n
    return balance * rate / (1 - (1 + rate) ** -n)


def remaining_for_payment(balance: Decimal, rate: Decimal, payment: Decimal) -> int:
    """Prazo (meses) que quita ``balance`` pagando ``payment`` por mês (Price)."""
    if balance <= 0:
        return 0
    if rate == 0:
        return math.ceil(balance / payment)
    ratio = 1 - balance * rate / payment
    if ratio <= 0:
        return MAX_MONTHS
    return max(1, math.ceil(-math.log(float(ratio)) / math.log(float(1 + rate))))


def add_months(day: dt.date, months: int, due_day: int | None = None) -> dt.date:
    index = day.year * 12 + day.month - 1 + months
    year, month = index // 12, index % 12 + 1
    target = due_day or day.day
    for d in (target, 30, 29, 28):
        try:
            return dt.date(year, month, d)
        except ValueError:
            continue
    raise ValueError("data inválida")


@dataclass
class Extra:
    date: dt.date
    amount: Decimal
    mode: str = "term"  # term | payment


@dataclass
class Row:
    kind: str  # installment | extra
    due_date: dt.date
    number: int | None
    amortization: Decimal
    interest: Decimal
    correction: Decimal
    fees: Decimal
    total: Decimal
    balance_after: Decimal


@dataclass
class State:
    balance: Decimal
    remaining: int  # prestações que faltam
    next_due: dt.date
    next_number: int


def run(
    state: State,
    *,
    system: str,
    annual_rate: Decimal,
    index_monthly_pct: Decimal = ZERO,
    monthly_fees: Decimal = ZERO,
    extras: list[Extra] | None = None,
    until: dt.date | None = None,
) -> tuple[list[Row], State]:
    """Evolui o financiamento a partir de ``state``. Para em ``until`` (inclusive) ou na quitação."""
    rate = monthly_rate(annual_rate)
    index = Decimal(index_monthly_pct) / 100
    pending = sorted(extras or [], key=lambda e: e.date)
    balance, remaining, due, number = state.balance, state.remaining, state.next_due, state.next_number
    anchor, step = state.next_due, 0  # dia de vencimento fixo (31 → último dia nos meses curtos)
    rows: list[Row] = []

    while balance > CENT / 2 and remaining > 0 and len(rows) < MAX_MONTHS * 2:
        if until is not None and due > until:
            # extras antes do limite ainda contam
            while pending and pending[0].date <= until:
                balance, remaining = _apply_extra(pending.pop(0), balance, remaining, rate, system, rows)
            break
        while pending and pending[0].date < due:
            balance, remaining = _apply_extra(pending.pop(0), balance, remaining, rate, system, rows)
            if balance <= CENT / 2:
                break
        if balance <= CENT / 2 or remaining <= 0:
            break

        correction = balance * index
        interest = (balance + correction) * rate
        if system == "sac":
            amort = balance / remaining
        else:
            amort = price_payment(balance, rate, remaining) - balance * rate
        if remaining == 1 or amort > balance:
            amort = balance
        balance = balance - amort
        fees = Decimal(monthly_fees)
        rows.append(
            Row(
                kind="installment",
                due_date=due,
                number=number,
                amortization=q(amort),
                interest=q(interest),
                correction=q(correction),
                fees=q(fees),
                total=q(amort + interest + correction + fees),
                balance_after=q(balance),
            )
        )
        remaining -= 1
        number += 1
        step += 1
        due = add_months(anchor, step)

    return rows, State(balance=q(max(balance, ZERO)), remaining=remaining, next_due=due, next_number=number)


def _apply_extra(extra: Extra, balance: Decimal, remaining: int, rate: Decimal, system: str, rows: list[Row]):
    amount = min(Decimal(extra.amount), balance)
    if system == "sac":
        installment_before = balance / remaining if remaining else balance
    else:
        installment_before = price_payment(balance, rate, remaining)
    balance -= amount
    if extra.mode == "term" and balance > 0:
        if system == "sac":
            remaining = max(1, math.ceil(balance / installment_before)) if installment_before > 0 else remaining
        else:
            remaining = min(remaining, remaining_for_payment(balance, rate, installment_before))
    rows.append(
        Row(
            kind="extra",
            due_date=extra.date,
            number=None,
            amortization=q(amount),
            interest=ZERO,
            correction=ZERO,
            fees=ZERO,
            total=q(amount),
            balance_after=q(balance),
        )
    )
    return balance, remaining
