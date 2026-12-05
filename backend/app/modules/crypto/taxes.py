"""Ganho de capital em cripto (pessoa física, regra vigente em 2026).

- Toda saída para terceiros conta como alienação: venda por reais, troca por outra cripto
  (inclusive stablecoin) ou pagamento. Transferência entre carteiras suas não conta; a pessoa
  pode marcar uma saída como "não foi venda" (ex.: envio para a própria conta na corretora).
- Ganho de cada operação = valor no dia − custo médio da quantidade que saiu.
- Isenção: se o total alienado no mês (todas as criptos somadas) for até R$ 35.000, o ganho do
  mês é isento. Acima disso, todo o ganho do mês é tributado.
- Alíquotas progressivas sobre o ganho: 15% até R$ 5 mi, 17,5% até R$ 10 mi, 20% até R$ 30 mi,
  22,5% acima. Prejuízo de uma operação não abate ganho (regra de ganho de capital).
- DARF código 4600 até o último dia útil do mês seguinte.

Exchanges no exterior seguem outra regra (sem isenção, apuração anual): fora do escopo daqui.
"""

import calendar
import datetime as dt
import uuid
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

ZERO = Decimal("0")
CENT = Decimal("0.01")
EXEMPTION = Decimal("35000")
BRACKETS = [
    (Decimal("5000000"), Decimal("0.15")),
    (Decimal("10000000"), Decimal("0.175")),
    (Decimal("30000000"), Decimal("0.20")),
    (None, Decimal("0.225")),
]
DARF_CODE = "4600"


@dataclass
class Sale:
    movement_id: uuid.UUID
    when: dt.datetime
    asset: str
    quantity: Decimal
    proceeds: Decimal | None  # valor recebido em R$ (informado) ou o valor de mercado do dia
    cost: Decimal | None  # custo médio da parte vendida
    counterparty: str | None
    informed: bool = False  # a pessoa informou quanto recebeu

    @property
    def gain(self) -> Decimal | None:
        if self.proceeds is None or self.cost is None:
            return None
        return self.proceeds - self.cost


@dataclass
class TaxMonth:
    month: str
    operations: int
    sales: Decimal
    gain: Decimal  # soma dos ganhos positivos
    loss: Decimal  # soma das perdas (informativo)
    exempt: bool
    tax: Decimal
    due_date: dt.date | None
    incomplete: bool  # alguma operação sem cotação ou sem custo


def progressive(gain: Decimal) -> Decimal:
    tax, previous = ZERO, ZERO
    for limit, rate in BRACKETS:
        top = gain if limit is None else min(gain, limit)
        if top > previous:
            tax += (top - previous) * rate
        if limit is None or gain <= limit:
            break
        previous = limit
    return tax


def due_date(month: str) -> dt.date:
    year, mon = (int(x) for x in month.split("-"))
    year, mon = (year + 1, 1) if mon == 12 else (year, mon + 1)
    day = dt.date(year, mon, calendar.monthrange(year, mon)[1])
    while day.weekday() >= 5:
        day -= dt.timedelta(days=1)
    return day


def months(sales: list[Sale]) -> list[TaxMonth]:
    grouped: dict[str, list[Sale]] = defaultdict(list)
    for s in sales:
        grouped[s.when.astimezone(dt.UTC).strftime("%Y-%m")].append(s)
    out = []
    for key in sorted(grouped):
        items = grouped[key]
        total = sum((s.proceeds or ZERO for s in items), ZERO)
        gains = [s.gain for s in items if s.gain is not None]
        gain = sum((g for g in gains if g > 0), ZERO)
        loss = sum((-g for g in gains if g < 0), ZERO)
        exempt = total <= EXEMPTION
        tax = ZERO if exempt else progressive(gain)
        out.append(TaxMonth(
            month=key, operations=len(items), sales=total.quantize(CENT), gain=gain.quantize(CENT),
            loss=loss.quantize(CENT), exempt=exempt, tax=tax.quantize(CENT),
            due_date=due_date(key) if tax > 0 else None,
            incomplete=any(s.gain is None for s in items),
        ))
    return out
