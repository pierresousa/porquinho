"""Leitura do "Evolução de Saldo Devedor Teórico" (SDT) do Sicoob/Bancoob — crédito imobiliário.

O PDF é lido só em memória. Guardamos apenas os dados do contrato e das prestações;
nome, CPF, endereço e número do contrato do mutuário são ignorados.

Layout (pdfplumber, uma linha de texto por linha do relatório). Cada prestação ocupa
quatro linhas:

    10/08/26 7.990 544,75                     ← vencimento, taxa, correção monetária
    321.929,60 1.001695                       ← saldo corrigido, índice (TR) do mês
    10/08/26 001/420 7.990 2.824,85 136,59 544,75 2.143,51 681,34 28,01 38,09 25,00 90,96 0,00
    3.006,91 321.248,26 10/08/26 3.006,91     ← encargo, saldo devedor, data e valor pago

Colunas da 3ª linha: A+J, amortização, correção, juros, amort.+corr., MIP, DFI, taxa,
FCVS+pendência, FGTS+desconto. A prestação 000 é o encargo do período de carência.
Amortizações extraordinárias aparecem como um bloco de texto livre.
"""

import datetime as dt
import re
from dataclasses import dataclass, field
from decimal import Decimal

from app.modules.imports.parsing.text import MONTHS_PT, parse_br_amount
from app.modules.imports.parsing.types import StatementError

AMOUNT = r"−?-?\d{1,3}(?:\.\d{3})*,\d{2}"
DATE = r"\d{2}/\d{2}/\d{2}"

ROW_RE = re.compile(rf"^({DATE}) (\d{{3}})/(\d{{3}}) ([\d.]+)((?: {AMOUNT}){{10}})$")
TAIL_RE = re.compile(rf"^({AMOUNT}) ({AMOUNT})(?: ({DATE}))?(?: ({AMOUNT}))?$")
CORR_RE = re.compile(rf"^({DATE}) ([\d.]+) ({AMOUNT})$")
CORR_TAIL_RE = re.compile(rf"^({AMOUNT}) (\d+\.\d+)$")


@dataclass
class ParsedEntry:
    kind: str  # installment | grace | extra
    due_date: dt.date
    number: int | None = None
    term: int | None = None
    amortization: Decimal = Decimal("0")
    interest: Decimal = Decimal("0")
    correction: Decimal = Decimal("0")
    insurance: Decimal = Decimal("0")  # MIP + DFI
    fees: Decimal = Decimal("0")  # taxa de administração + FCVS/pendências
    total: Decimal = Decimal("0")  # encargo (ou valor amortizado, no caso de "extra")
    balance_after: Decimal = Decimal("0")
    paid_on: dt.date | None = None
    paid_amount: Decimal | None = None
    index_factor: Decimal | None = None  # ex.: 1.001695 (TR do mês)
    extra_mode: str | None = None  # term | payment
    installments_reduced: int | None = None


@dataclass
class ParsedFinancing:
    lender: str
    system: str  # price | sac
    principal: Decimal
    annual_rate: Decimal
    term_months: int
    signed_on: dt.date | None
    first_due: dt.date | None
    index_name: str | None
    property_value: Decimal | None
    cet_pct: Decimal | None
    entries: list[ParsedEntry] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def is_sicoob_financing(text: str) -> bool:
    upper = text.upper()
    return "SALDO DEVEDOR" in upper and ("BANCOOB" in upper or "SICOOB" in upper) and "PREST" in upper


def _norm(text: str) -> str:
    return text.replace("−", "-").replace("–", "-").replace("\xa0", " ")


def _short_date(raw: str) -> dt.date:
    day, month, year = (int(p) for p in raw.split("/"))
    return dt.date(2000 + year, month, day)


def _long_date(raw: str) -> dt.date | None:
    m = re.match(r"(\d{1,2})/([A-Za-z]{3})/(\d{4})", raw)
    if not m:
        return None
    month = MONTHS_PT.get(m.group(2).upper())
    return dt.date(int(m.group(3)), month, int(m.group(1))) if month else None


def _field(text: str, label: str, pattern: str) -> str | None:
    m = re.search(label + r"\s*:\s*(" + pattern + ")", text)
    return m.group(1) if m else None


def _amount(raw: str) -> Decimal:
    return parse_br_amount(raw.replace("−", "-"))


def _extra_blocks(text: str) -> list[ParsedEntry]:
    entries = []
    compact = re.sub(r"\s+", "", text.upper())
    for block in compact.split("AMORTIZACAOEXTRAORDINARIA")[1:]:
        date = re.search(r"DATADAAMORTIZACAO:(\d{2})\.(\d{2})\.(\d{2})", block)
        value = re.search(r"VALORDAAMORTIZACAO:R\$(" + AMOUNT + ")", block)
        balance = re.search(r"NOVOSALDONAAMORTIZACAO:R\$(" + AMOUNT + ")", block)
        if not (date and value and balance):
            continue
        reduced = re.search(r"QTDE\.?PRESTACOES:(\d{3})", block)
        mode = "payment" if "REDUCAODAPRESTACAO" in block or "REDUCAODOVALOR" in block else "term"
        amount = _amount(value.group(1))
        entries.append(
            ParsedEntry(
                kind="extra",
                due_date=dt.date(2000 + int(date.group(3)), int(date.group(2)), int(date.group(1))),
                amortization=amount,
                total=amount,
                balance_after=_amount(balance.group(1)),
                paid_on=dt.date(2000 + int(date.group(3)), int(date.group(2)), int(date.group(1))),
                paid_amount=amount,
                extra_mode=mode,
                installments_reduced=int(reduced.group(1)) if reduced and mode == "term" else None,
            )
        )
    return entries


def parse(pages: list[str]) -> ParsedFinancing:
    text = _norm("\n".join(pages))
    flat = " ".join(text.split())

    principal = _field(flat, r"Valor Financ\.", AMOUNT)
    rate = _field(flat, r"Juros", r"[\d.]+")
    term = _field(flat, r"Prazo", r"\d+")
    if not (principal and rate and term):
        raise StatementError("Não encontrei os dados do contrato (valor financiado, juros e prazo) neste PDF.")

    plan = (_field(flat, r"Plano", r"[A-Z/]+") or "").upper()
    system = "sac" if "SAC" in plan else "price"
    index = _field(flat, r"Ind\.Reaj", r"[A-Z]+")
    cet = _field(flat, r"CET", r"[\d.]+")
    evaluation = _field(flat, r"Valor Avaliacao", AMOUNT)
    signed = _field(flat, r"Data Assinatura", r"\d{1,2}/[A-Za-z]{3}/\d{4}")
    first = _field(flat, r"Venc\. 1a\. Prest\.", r"\d{1,2}/[A-Za-z]{3}/\d{4}")

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    entries: list[ParsedEntry] = []
    pending_factor: Decimal | None = None
    for k, line in enumerate(lines):
        if CORR_RE.match(line) and k + 1 < len(lines):
            tail = CORR_TAIL_RE.match(lines[k + 1])
            if tail:
                pending_factor = Decimal(tail.group(2))
            continue
        row = ROW_RE.match(line)
        if not row:
            continue
        tail = TAIL_RE.match(lines[k + 1]) if k + 1 < len(lines) else None
        if not tail:
            raise StatementError("Formato inesperado numa linha de prestação do financiamento.")
        values = [_amount(v) for v in row.group(5).split()]
        _aj, amort, corr, interest, _amort_corr, mip, dfi, fee, fcvs, _fgts = values
        number = int(row.group(2))
        paid_amount = _amount(tail.group(4)) if tail.group(4) else None
        entries.append(
            ParsedEntry(
                kind="grace" if number == 0 else "installment",
                due_date=_short_date(row.group(1)),
                number=number,
                term=int(row.group(3)),
                # Na carência a amortização vem negativa (juros incorporados); guardamos o efeito líquido.
                amortization=amort + corr if number == 0 else amort,
                interest=interest,
                correction=Decimal("0") if number == 0 else corr,
                insurance=mip + dfi,
                fees=fee + fcvs,
                total=_amount(tail.group(1)),
                balance_after=_amount(tail.group(2)),
                paid_on=_short_date(tail.group(3)) if tail.group(3) else None,
                paid_amount=paid_amount if paid_amount and paid_amount > 0 else None,
                index_factor=pending_factor,
            )
        )
        pending_factor = None

    entries.extend(_extra_blocks(text))
    if not any(e.kind == "installment" for e in entries):
        raise StatementError("Não encontrei prestações neste extrato de financiamento.")
    entries.sort(key=lambda e: (e.due_date, 0 if e.kind != "extra" else 1))

    return ParsedFinancing(
        lender="Sicoob",
        system=system,
        principal=_amount(principal),
        annual_rate=Decimal(rate),
        term_months=int(term),
        signed_on=_long_date(signed) if signed else None,
        first_due=_long_date(first) if first else None,
        index_name=index if index and index not in {"NAO", "N"} else None,
        property_value=_amount(evaluation) if evaluation else None,
        cet_pct=Decimal(cet) if cet else None,
        entries=entries,
    )
