"""Banco Inter: extrato da conta (PDF e CSV) e fatura do cartão (PDF).

Conta (PDF):
    10 de Setembro de 2026 Saldo do dia: R$ 77,82 ...
    Pix enviado: "Cp :10573521-Fulano" -R$ 75,00 R$ 77,82        ← valor e saldo após

Conta (CSV, separador ";"):
    Data Lançamento;Histórico;Descrição;Valor;Saldo

Fatura (PDF), seção "Despesas da fatura", um bloco por cartão:
    13 de out. 2025 CP PARC SHOPPING INTER (Parcela 10 de 10) - R$ 356,90
    13 de jul. 2026 PAGTO DEBITO AUTOMATICO - + R$ 356,90
"""

import datetime as dt
import re
from decimal import Decimal

from app.modules.imports.parsing.text import (
    BR_AMOUNT,
    MONTHS_PT,
    add_months,
    checking_kind,
    collapse,
    normalize,
    parse_br_amount,
)
from app.modules.imports.parsing.types import ParsedStatement, ParsedTransaction, StatementError

LONG_DATE = r"(\d{1,2}) de ([A-Za-zçÇ]{3,})\.?(?: de)? (\d{4})"
_DAY_HEADER = re.compile(rf"^{LONG_DATE}\b.*saldo do dia", re.IGNORECASE)
_DAY_BALANCE = re.compile(rf"saldo do dia:?\s*(-?)\s*R\$ ?(-?)\s*({BR_AMOUNT})", re.IGNORECASE)
_CHECKING_ROW = re.compile(rf"^(.+?)\s+(-?)R\$ ?({BR_AMOUNT})\s+-?R\$ ?{BR_AMOUNT}$")
_CARD_ROW = re.compile(rf"^{LONG_DATE}\s+(.+?)\s+(?:-\s+)?(\+\s*)?R\$ ?({BR_AMOUNT})$")
_PERIOD = re.compile(r"Per[ií]odo:?\s*(\d{2}/\d{2}/\d{4})\s*a\s*(\d{2}/\d{2}/\d{4})", re.IGNORECASE)
_INSTALLMENT = re.compile(r"\(?\s*parcela\s+(\d{1,3})\s+de\s+(\d{1,3})\s*\)?", re.IGNORECASE)
_DUE = re.compile(r"(\d{2}/\d{2}/\d{4})")


def _br_date(raw: str) -> dt.date:
    d, m, y = (int(x) for x in raw.split("/"))
    return dt.date(y, m, d)


def _long_date(day: str, month: str, year: str) -> dt.date:
    number = MONTHS_PT.get(normalize(month)[:3].upper())
    if number is None:
        raise StatementError(f"Mês inválido no extrato do Inter: {month!r}")
    return dt.date(int(year), number, int(day))


def clean_description(raw: str) -> str:
    """'Pix enviado: "Fulano"' → 'Pix enviado · Fulano'."""
    text = collapse(raw)
    match = re.match(r'^([^:"]+?):\s*"?(.*?)"?$', text)
    if match and match.group(2):
        detail = match.group(2).strip()
        # Códigos do Pix antes do nome: "00019 328788953 FULANO", "Cp :10573521-Fulano"
        detail = re.sub(r"^(?:\d{3,}\s+\d{5,}\s+|cp\s*:\s*\d+\s*-\s*)", "", detail, flags=re.IGNORECASE)
        return f"{match.group(1).strip()} · {detail}"
    return text


# ------------------------------------------------------------------ conta (PDF)


def is_checking_pdf(full_norm: str) -> bool:
    return "saldo do dia" in full_norm and ("banco inter" in full_norm or "instituicao: banco inter" in full_norm)


def parse_checking_pdf(pages: list[str]) -> ParsedStatement:
    text = "\n".join(pages)
    period = _PERIOD.search(text)
    txs: list[ParsedTransaction] = []
    day: dt.date | None = None
    balances: dict[dt.date, Decimal] = {}
    for line in (collapse(x) for x in text.splitlines()):
        header = _DAY_HEADER.match(line)
        if header:
            day = _long_date(*header.groups())
            saldo = _DAY_BALANCE.search(line)
            if day and saldo:
                value = parse_br_amount(saldo.group(3))
                balances[day] = -value if "-" in (saldo.group(1) + saldo.group(2)) else value
            continue
        if day is None:
            continue
        row = _CHECKING_ROW.match(line)
        if not row:
            continue
        amount = parse_br_amount(row.group(3))
        if row.group(2) == "-":
            amount = -amount
        if amount == 0:
            continue
        raw = row.group(1)
        txs.append(ParsedTransaction(day, amount, clean_description(raw), checking_kind(raw, amount)))
    if not txs:
        raise StatementError("Não encontrei lançamentos neste extrato do Inter.")
    last = max(balances) if balances else None
    return ParsedStatement(
        "inter", "checking", "pdf", txs,
        _br_date(period.group(1)) if period else min(t.date for t in txs),
        _br_date(period.group(2)) if period else max(t.date for t in txs),
        balance=(last, balances[last]) if last else None,
    )


# ------------------------------------------------------------------- conta (CSV)


def _is_header(line: str) -> bool:
    return normalize(line) == "data lancamento historico descricao valor saldo" and ";" in line


def is_checking_csv(text: str) -> bool:
    return any(_is_header(line) for line in text.splitlines()[:12])


def parse_checking_csv(text: str) -> ParsedStatement:
    lines = text.splitlines()
    period = _PERIOD.search("\n".join(lines[:6]).replace(";", ""))
    start = next((i for i, line in enumerate(lines) if _is_header(line)), None)
    if start is None:
        raise StatementError("CSV do Inter sem o cabeçalho dos lançamentos.")
    txs: list[ParsedTransaction] = []
    for line in lines[start + 1:]:
        parts = [p.strip() for p in line.split(";")]
        if len(parts) < 4 or not re.match(r"\d{2}/\d{2}/\d{4}$", parts[0]):
            continue
        history, detail, raw_value = parts[1], parts[2], parts[3]
        amount = parse_br_amount(raw_value)
        if amount == 0:
            continue
        description = f"{history} · {detail}" if detail and normalize(detail) != normalize(history) else history
        txs.append(ParsedTransaction(_br_date(parts[0]), amount, collapse(description), checking_kind(history, amount)))
    if not txs:
        raise StatementError("Não encontrei lançamentos neste CSV do Inter.")
    return ParsedStatement(
        "inter", "checking", "csv", txs,
        _br_date(period.group(1)) if period else min(t.date for t in txs),
        _br_date(period.group(2)) if period else max(t.date for t in txs),
    )


# ------------------------------------------------------------------ fatura (PDF)


def is_card_pdf(full_norm: str) -> bool:
    return "despesas da fatura" in full_norm and ("banco inter" in full_norm or "cartao inter" in full_norm
                                                   or "inter loop" in full_norm or "super app" in full_norm)


def parse_card_pdf(pages: list[str]) -> ParsedStatement:
    text = "\n".join(pages)
    due = None
    for i, line in enumerate(text.splitlines()):
        if "vencimento" in normalize(line):
            found = _DUE.search(" ".join(text.splitlines()[i:i + 3]))
            if found:
                due = _br_date(found.group(1))
                break
    # A fatura fecha ~7 dias antes do vencimento.
    period_end = due - dt.timedelta(days=7) if due else None
    period_start = add_months(period_end, -1) + dt.timedelta(days=1) if period_end else None

    txs: list[ParsedTransaction] = []
    in_section = False
    for line in (collapse(x) for x in text.splitlines()):
        n = normalize(line)
        if n.startswith("despesas da fatura"):
            in_section = True
            continue
        if not in_section:
            continue
        if n.startswith(("proxima fatura", "encargos financeiros", "1. pagamento total")):
            in_section = False
            continue
        row = _CARD_ROW.match(line)
        if not row:
            continue
        day = _long_date(row.group(1), row.group(2), row.group(3))
        description = row.group(4).rstrip(" -").strip()
        amount = parse_br_amount(row.group(6))
        credit = bool(row.group(5))
        no = total = None
        inst = _INSTALLMENT.search(description)
        if inst and 1 <= int(inst.group(1)) <= int(inst.group(2)):
            no, total = int(inst.group(1)), int(inst.group(2))
            description = _INSTALLMENT.sub("", description).strip()
            # Parcela de compra antiga: entra na data desta fatura.
            if period_start and day < period_start:
                day = period_start
        if credit:
            kind = "card_payment" if re.search(r"\b(pagto|pagamento)\b", normalize(description)) else "refund"
            signed = amount
        else:
            kind, signed = "expense", -amount
        if kind == "card_payment":
            description = "Pagamento da fatura"
        txs.append(ParsedTransaction(day, Decimal(signed), description, kind, no, total))
    if not txs:
        raise StatementError("Não encontrei lançamentos nesta fatura do Inter.")
    return ParsedStatement(
        "inter", "credit_card", "pdf", txs,
        period_start or min(t.date for t in txs),
        period_end or max(t.date for t in txs),
    )
