"""Nubank: conta (CSV, PDF) e cartão de crédito (CSV, PDF)."""

import csv
import datetime as dt
import io
import re
from decimal import Decimal

from app.modules.imports.parsing.text import (
    BR_AMOUNT,
    MONTHS_PT,
    checking_kind,
    collapse,
    date_with_inferred_year,
    normalize,
    parse_br_amount,
    parse_flex_amount,
    parse_installment,
)
from app.modules.imports.parsing.types import ParsedStatement, ParsedTransaction, StatementError

_TRANSFER_RE = re.compile(
    r"^Transfer[êe]ncia\s+(enviada|recebida)(\s+pelo\s+Pix)?\s*-?\s*(.*)$", re.IGNORECASE
)
_CARD_PREFIX_RE = re.compile(r"^[•·*]{2,}\s*\d{4}\s+")


def clean_description(raw: str) -> str:
    """'Transferência enviada pelo Pix - FULANO - CPF - BANCO…' → 'Pix enviado · FULANO'.

    Igual para CSV e PDF, que escrevem a mesma movimentação de formas diferentes.
    """
    text = collapse(raw)
    match = _TRANSFER_RE.match(text)
    if not match:
        return text
    sent = match.group(1).lower() == "enviada"
    if match.group(2):
        label = "Pix enviado" if sent else "Pix recebido"
    else:
        label = "Transferência enviada" if sent else "Transferência recebida"
    name = match.group(3).split(" - ")[0].strip(" -")
    return f"{label} · {name}" if name else label


def _card_description(raw: str) -> str:
    return _CARD_PREFIX_RE.sub("", collapse(raw))


def _card_transaction(day: dt.date, title: str, value: Decimal) -> ParsedTransaction:
    """``value`` no sentido da fatura: positivo = compra, negativo = crédito/pagamento."""
    description = _card_description(title)
    no, total = parse_installment(description)
    if value < 0:
        n = normalize(description)
        if n.startswith("pagamento"):
            return ParsedTransaction(day, -value, "Pagamento da fatura", "card_payment")
        return ParsedTransaction(day, -value, description, "refund", no, total)
    return ParsedTransaction(day, -value, description, "expense", no, total)


# ------------------------------------------------------------------- CSV


def _header_map(fieldnames: list[str] | None) -> dict[str, str]:
    return {normalize(name or ""): name for name in (fieldnames or [])}


def is_checking_csv(header: str) -> bool:
    cols = set(normalize(header).split())
    return {"data", "valor", "identificador", "descricao"} <= cols


def is_card_csv(header: str) -> bool:
    return normalize(header).split() == ["date", "title", "amount"]


def parse_checking_csv(text: str) -> ParsedStatement:
    reader = csv.DictReader(io.StringIO(text))
    cols = _header_map(reader.fieldnames)
    txs: list[ParsedTransaction] = []
    for row in reader:
        raw_date = (row.get(cols["data"]) or "").strip()
        if not raw_date:
            continue
        try:
            day = dt.datetime.strptime(raw_date, "%d/%m/%Y").date()
        except ValueError as exc:
            raise StatementError(f"Data inválida no CSV: {raw_date!r}") from exc
        amount = parse_flex_amount(row[cols["valor"]])
        raw_description = row.get(cols["descricao"]) or ""
        txs.append(
            ParsedTransaction(
                date=day,
                amount=amount,
                description=clean_description(raw_description),
                kind=checking_kind(raw_description, amount),
                external_id=(row.get(cols["identificador"]) or "").strip() or None,
            )
        )
    return ParsedStatement("nubank", "checking", "csv", txs)


def parse_card_csv(text: str) -> ParsedStatement:
    reader = csv.DictReader(io.StringIO(text))
    cols = _header_map(reader.fieldnames)
    txs: list[ParsedTransaction] = []
    for row in reader:
        raw_date = (row.get(cols["date"]) or "").strip()
        if not raw_date:
            continue
        try:
            day = dt.date.fromisoformat(raw_date)
        except ValueError as exc:
            raise StatementError(f"Data inválida no CSV: {raw_date!r}") from exc
        txs.append(_card_transaction(day, row[cols["title"]], parse_flex_amount(row[cols["amount"]])))
    return ParsedStatement("nubank", "credit_card", "csv", txs)


# ------------------------------------------------------------------- PDF

_MONTH = "|".join(MONTHS_PT)


def is_card_pdf(full_text_norm: str) -> bool:
    return "nu pagamentos" in full_text_norm and "transacoes de" in full_text_norm


def is_checking_pdf(full_text_norm: str) -> bool:
    return "movimentacoes" in full_text_norm and "nubank" in full_text_norm and (
        "total de entradas" in full_text_norm or "total de saidas" in full_text_norm
    )


_CARD_LINE = re.compile(rf"^(\d{{2}}) ({_MONTH}) (.+?) ([−-])?R\$ ?({BR_AMOUNT})$")
_CARD_PERIOD = re.compile(rf"TRANSAÇÕES DE (\d{{2}}) ({_MONTH}) A (\d{{2}}) ({_MONTH})")
_CARD_ISSUE = re.compile(rf"EMISSÃO E ENVIO (\d{{2}}) ({_MONTH}) (\d{{4}})")


def parse_card_pdf(pages: list[str]) -> ParsedStatement:
    full = "\n".join(pages)
    issue = _CARD_ISSUE.search(full)
    if not issue:
        raise StatementError("Não encontrei a data de emissão da fatura do Nubank.")
    closing = dt.date(int(issue.group(3)), MONTHS_PT[issue.group(2)], int(issue.group(1)))

    period = _CARD_PERIOD.search(full)
    period_start = period_end = None
    if period:
        period_start = date_with_inferred_year(int(period.group(1)), MONTHS_PT[period.group(2)], closing)
        period_end = date_with_inferred_year(int(period.group(3)), MONTHS_PT[period.group(4)], closing)

    txs: list[ParsedTransaction] = []
    started = False
    for page in pages:
        for line in page.splitlines():
            line = line.strip()
            if line.startswith("TRANSAÇÕES DE"):
                started = True
                continue
            if not started:
                continue
            match = _CARD_LINE.match(line)
            if not match:
                continue
            day = date_with_inferred_year(int(match.group(1)), MONTHS_PT[match.group(2)], closing)
            value = parse_br_amount(match.group(5))
            if match.group(4):
                value = -value
            txs.append(_card_transaction(day, match.group(3), value))

    if not started:
        raise StatementError("Não encontrei a lista de transações na fatura do Nubank.")
    return ParsedStatement("nubank", "credit_card", "pdf", txs, period_start, period_end)


_DAY_HEADER = re.compile(rf"^(\d{{2}}) ({_MONTH}) (\d{{4}})(?:\s+Total de (entradas|saídas)\b.*)?$")
_TOTAL_LINE = re.compile(r"^Total de (entradas|saídas)\s*[+-]?\s*" + BR_AMOUNT + "$")
_AMOUNT_AT_END = re.compile(rf"^(.*\S)\s+({BR_AMOUNT})$")
_PAGE_FOOTER = (
    "Tem alguma dúvida",
    "O saldo líquido",
    "Não nos responsabilizamos",
    "Asseguramos",
    "Nu Financeira",
    "Extrato gerado",
)


def parse_checking_pdf(pages: list[str]) -> ParsedStatement:
    txs: list[ParsedTransaction] = []
    raw: list[list[str]] = []  # descrições brutas (podem continuar na linha seguinte)
    started = False
    day: dt.date | None = None
    sign = -1

    for page in pages:
        in_body = False
        for line in page.splitlines():
            line = line.strip()
            if not line:
                continue
            if line.startswith(_PAGE_FOOTER):
                in_body = False
                continue
            if "VALORES EM R$" in line:
                in_body = True
                continue
            if line == "Movimentações":
                started = True
                continue
            if not (started and in_body):
                continue

            header = _DAY_HEADER.match(line)
            if header:
                day = dt.date(int(header.group(3)), MONTHS_PT[header.group(2)], int(header.group(1)))
                if header.group(4):
                    sign = 1 if header.group(4) == "entradas" else -1
                continue
            total = _TOTAL_LINE.match(line)
            if total:
                sign = 1 if total.group(1) == "entradas" else -1
                continue
            match = _AMOUNT_AT_END.match(line)
            if match and day is not None:
                amount = parse_br_amount(match.group(2)) * sign
                txs.append(ParsedTransaction(day, amount, "", "expense"))
                raw.append([match.group(1)])
            elif raw:
                raw[-1].append(line)  # continuação da descrição anterior

    for tx, parts in zip(txs, raw, strict=True):
        full_description = " ".join(parts)
        tx.description = clean_description(full_description)
        tx.kind = checking_kind(full_description, tx.amount)

    if not started:
        raise StatementError("Não encontrei as movimentações no extrato do Nubank.")
    period_start = min((t.date for t in txs), default=None)
    period_end = max((t.date for t in txs), default=None)
    return ParsedStatement("nubank", "checking", "pdf", txs, period_start, period_end)
