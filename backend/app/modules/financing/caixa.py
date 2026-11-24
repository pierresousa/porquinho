"""Leitura do "Demonstrativo de Evolução - Habitação" da Caixa.

O PDF é lido só em memória; nome, CPF, endereço e número do contrato são ignorados.

Traz o saldo devedor teórico, prazo total e remanescente, taxa e sistema, e as últimas
prestações pagas (com A+J somados). O valor financiado e a divisão amortização × juros de
cada prestação não aparecem: calculamos de trás para frente pela Tabela Price/SAC,
a partir do saldo atual (sem TR), e avisamos que são estimativas.

Linha de prestação paga:
    01/11/2026 03/11/2026 10 310 1.000,41 22,39 25,00 0,00 0,00 0 / 0,00 0,00 1.047,80 1.047,82 -0,02
    venc.      pagamento  nº tipo A+J     seguro taxa mora subs. FGTS q/v  dif.  devido   pago     dif.
"""

import datetime as dt
import re
from decimal import Decimal

from app.modules.financing.engine import add_months, monthly_rate
from app.modules.financing.sicoob import AMOUNT, ParsedEntry, ParsedFinancing
from app.modules.imports.parsing.text import BR_AMOUNT, normalize, parse_br_amount
from app.modules.imports.parsing.types import StatementError

A = rf"(-?{BR_AMOUNT})"
_ROW = re.compile(
    r"^(\d{2}/\d{2}/\d{4}) (\d{2}/\d{2}/\d{4}) (\d+) (\d+) "
    rf"{A} {A} {A} {A} {A} \d+ / {A} {A} {A} {A} {A}$"
)
CENT = Decimal("0.01")


def is_caixa_financing(text: str) -> bool:
    n = normalize(text)
    return "demonstrativo de evolucao" in n and "habitacao" in n and "saldo devedor" in n


def _amt(raw: str) -> Decimal:
    return parse_br_amount(raw)


def _date(raw: str) -> dt.date:
    d, m, y = raw.split("/")
    year = int(y) + (2000 if len(y) == 2 else 0)
    return dt.date(year, int(m), int(d))


def _search(pattern: str, text: str) -> re.Match | None:
    return re.search(pattern, text, re.IGNORECASE)


def parse(pages: list[str]) -> ParsedFinancing:
    text = "\n".join(pages).replace("−", "-")
    flat = " ".join(text.split())

    term = _search(r"Prazo do Financiamento (\d+) meses", flat)
    remaining = _search(r"Prazo Remanescente (\d+) meses", flat)
    rate = _search(r"Taxa de Juros Nominal com Relacionamento ([\d.,]+)\s*%", flat) or _search(
        r"Taxa de Juros Contratual Nominal ([\d.,]+)\s*%", flat
    )
    balance = _search(r"Saldo Devedor Te[óo]rico em (\d{2}/\d{2}/\d{2,4}).*?Valor R\$ ?(" + AMOUNT + ")", flat)
    if not (term and remaining and rate and balance):
        raise StatementError("Não encontrei prazo, taxa ou saldo devedor neste demonstrativo da Caixa.")
    system_raw = (_search(r"Sistema de Amortiza[çc][ãa]o (\w+)", flat) or [None, "TP"])[1].upper()
    system = "sac" if system_raw.startswith("SAC") else "price"
    index = _search(r"Indexador do Saldo (\w+)", flat)

    term_months = int(term.group(1))
    paid_count = term_months - int(remaining.group(1))
    annual = Decimal(rate.group(1).replace(".", "").replace(",", "."))
    i = monthly_rate(annual)
    current_balance = _amt(balance.group(2))

    rows = []
    for line in text.splitlines():
        m = _ROW.match(" ".join(line.split()))
        if m:
            rows.append(m)
    if not rows:
        raise StatementError("Não encontrei prestações pagas neste demonstrativo da Caixa.")
    rows.sort(key=lambda m: _date(m.group(1)))
    latest_due = _date(rows[-1].group(1))

    # De trás para frente: saldo antes = (saldo depois + A+J) / (1 + i)   [Price, sem TR]
    entries: list[ParsedEntry] = []
    after = current_balance
    for m in reversed(rows):
        due = _date(m.group(1))
        months_back = (latest_due.year - due.year) * 12 + latest_due.month - due.month
        aj = _amt(m.group(5))
        if system == "sac":
            remaining_then = int(remaining.group(1)) + months_back + 1
            before = after * remaining_then / (remaining_then - 1) if remaining_then > 1 else after + aj
        else:
            before = (after + aj) / (1 + i)
        interest = (before * i).quantize(CENT)
        amort = (aj - interest).quantize(CENT)
        entries.append(
            ParsedEntry(
                kind="installment",
                due_date=due,
                number=paid_count - months_back,
                term=term_months,
                amortization=amort,
                interest=interest,
                correction=Decimal("0"),
                insurance=_amt(m.group(6)),
                fees=_amt(m.group(7)) + _amt(m.group(8)),
                total=_amt(m.group(12)),
                balance_after=after.quantize(CENT),
                paid_on=_date(m.group(2)),
                paid_amount=_amt(m.group(13)),
            )
        )
        after = before
    entries.reverse()

    # Valor financiado estimado (Price): B_k = P · ((1+i)^n − (1+i)^k) / ((1+i)^n − 1)
    n, k = term_months, paid_count
    if system == "sac":
        principal = current_balance * n / max(n - k, 1)
    else:
        growth_n, growth_k = (1 + i) ** n, (1 + i) ** k
        principal = current_balance * (growth_n - 1) / (growth_n - growth_k)
    first_due = add_months(latest_due, -(paid_count - 1))

    return ParsedFinancing(
        lender="Caixa",
        system=system,
        principal=principal.quantize(CENT),
        annual_rate=annual,
        term_months=term_months,
        signed_on=None,
        first_due=first_due,
        index_name=index.group(1).upper() if index and index.group(1).upper() not in {"NAO", "SEM"} else None,
        property_value=None,
        cet_pct=None,
        entries=entries,
        warnings=[
            "A Caixa não informa o valor financiado nem a divisão entre amortização e juros de cada "
            "prestação: esses números são estimados a partir do saldo devedor atual.",
        ],
    )
