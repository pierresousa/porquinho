"""Regras de preço médio e imposto de renda da renda variável (pessoa física, operações comuns).

Preço médio (como pede a Receita): compras somam quantidade × preço + custos; vendas não
mudam o preço médio. Desdobramento/grupamento multiplica a quantidade e divide o preço médio.

IR mensal (operações comuns/swing trade; day trade não é tratado):
- Ações: isentas se o total VENDIDO no mês (todas as ações) for até R$ 20.000; senão 15%
  sobre o lucro. Prejuízo de mês isento também pode ser compensado depois.
- BDR e ETF de renda variável: 15%, sem isenção. Compensam prejuízo com ações (mesma alíquota).
- FII: 20%, sem isenção, prejuízo só compensa com FII.
- IRRF "dedo-duro" de 0,005% sobre as vendas é abatido do imposto.
- DARF (código 6015) abaixo de R$ 10 acumula para o mês seguinte.
"""

import datetime as dt
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
ZERO = Decimal("0")
EXEMPTION = Decimal("20000")
IRRF_RATE = Decimal("0.00005")
DARF_MIN = Decimal("10")
RATES = {"comum": Decimal("0.15"), "fii": Decimal("0.20")}


def q(v: Decimal) -> Decimal:
    return Decimal(v).quantize(CENT, rounding=ROUND_HALF_UP)


def pool_of(asset_type: str) -> str:
    return "fii" if asset_type == "fii" else "comum"


@dataclass
class Trade:
    ticker: str
    asset_type: str
    side: str
    date: dt.date
    quantity: Decimal
    price: Decimal
    fees: Decimal


@dataclass
class Position:
    ticker: str
    asset_type: str
    quantity: Decimal = ZERO
    cost: Decimal = ZERO  # custo total da posição atual
    realized: Decimal = ZERO
    first_buy: dt.date | None = None

    @property
    def average(self) -> Decimal:
        return self.cost / self.quantity if self.quantity > 0 else ZERO


@dataclass
class Sale:
    date: dt.date
    ticker: str
    asset_type: str
    gross: Decimal
    result: Decimal


@dataclass
class MonthTax:
    month: str
    sales_acoes: Decimal = ZERO
    sales_total: Decimal = ZERO
    result: dict = field(default_factory=lambda: {"acao": ZERO, "comum": ZERO, "fii": ZERO})
    exempt: bool = False
    exempt_profit: Decimal = ZERO
    taxable: dict = field(default_factory=lambda: {"comum": ZERO, "fii": ZERO})
    tax: Decimal = ZERO
    irrf: Decimal = ZERO
    darf: Decimal = ZERO  # a pagar neste mês (inclui acumulado < R$ 10)
    carried: Decimal = ZERO  # valor abaixo de R$ 10 levado ao mês seguinte
    losses_after: dict = field(default_factory=dict)


def positions(trades: list[Trade]) -> tuple[dict[str, Position], list[Sale]]:
    book: dict[str, Position] = {}
    sales: list[Sale] = []
    for t in sorted(trades, key=lambda t: (t.date, {"split": 0, "buy": 1, "sell": 2}[t.side])):
        p = book.setdefault(t.ticker, Position(t.ticker, t.asset_type))
        p.asset_type = t.asset_type
        if t.side == "buy":
            p.quantity += t.quantity
            p.cost += t.quantity * t.price + t.fees
            p.first_buy = p.first_buy or t.date
        elif t.side == "split":
            p.quantity *= t.quantity  # custo total não muda; preço médio se ajusta
        else:
            qty = min(t.quantity, p.quantity)
            avg = p.average
            gross = t.quantity * t.price
            result = gross - t.fees - qty * avg
            p.realized += result
            p.cost -= qty * avg
            p.quantity -= qty
            if p.quantity <= 0:
                p.quantity, p.cost = ZERO, ZERO
            sales.append(Sale(t.date, t.ticker, t.asset_type, gross, result))
    return book, sales


def monthly_tax(sales: list[Sale]) -> list[MonthTax]:
    months: dict[str, MonthTax] = {}
    for s in sales:
        key = s.date.strftime("%Y-%m")
        m = months.setdefault(key, MonthTax(key))
        m.sales_total += s.gross
        if s.asset_type == "acao":
            m.sales_acoes += s.gross
            m.result["acao"] += s.result
        elif s.asset_type == "fii":
            m.result["fii"] += s.result
        else:
            m.result["comum"] += s.result

    losses = {"comum": ZERO, "fii": ZERO}  # prejuízo acumulado (valor positivo)
    carry = ZERO
    out = []
    for key in sorted(months):
        m = months[key]
        m.exempt = m.sales_acoes <= EXEMPTION
        acao = m.result["acao"]
        comum = m.result["comum"]
        if m.exempt:
            if acao > 0:
                m.exempt_profit = acao
            else:
                comum += acao  # prejuízo em mês isento também é compensável
        else:
            comum += acao
        base = {"comum": comum, "fii": m.result["fii"]}
        tax = ZERO
        for pool, value in base.items():
            if value < 0:
                losses[pool] += -value
                continue
            used = min(losses[pool], value)
            losses[pool] -= used
            m.taxable[pool] = value - used
            tax += (value - used) * RATES[pool]
        m.irrf = q(m.sales_total * IRRF_RATE) if tax > 0 else ZERO
        m.tax = q(tax)
        due = max(q(tax - m.irrf), ZERO) + carry
        if due < DARF_MIN:
            m.carried, m.darf, carry = due, ZERO, due
        else:
            m.darf, m.carried, carry = q(due), ZERO, ZERO
        m.losses_after = {k: q(v) for k, v in losses.items()}
        out.append(m)
    return out


def by_year_incomes(incomes: list[tuple[dt.date, Decimal]]) -> dict[int, Decimal]:
    totals: dict[int, Decimal] = defaultdict(lambda: ZERO)
    for day, amount in incomes:
        totals[day.year] += amount
    return dict(totals)
