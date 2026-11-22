"""Itaú: extrato de conta corrente (PDF) e fatura do cartão (PDF)."""

import datetime as dt
import re

from app.modules.imports.parsing.text import (
    BR_AMOUNT,
    add_months,
    checking_kind,
    collapse,
    date_with_inferred_year,
    normalize,
    parse_br_amount,
)
from app.modules.imports.parsing.types import ParsedStatement, ParsedTransaction, StatementError

# Categoria que o próprio Itaú imprime abaixo de cada compra → categoria padrão do Porquinho.
ITAU_CATEGORY_HINTS = {
    "transporte": "transporte",
    "restaurante": "restaurantes",
    "supermercado": "mercado",
    "saude": "saude",
    "vestuario": "vestuario",
    "casa": "moradia",
    "lazer": "lazer",
    "educacao": "educacao",
    "viagem": "viagem",
    "turismo": "viagem",
    "hotel": "viagem",
    "eletronicos": "compras",
    "eletronics": "compras",
    "retail": "compras",
}


def is_card_pdf(full_text_norm: str) -> bool:
    return "resumo da fatura" in full_text_norm and "itau" in full_text_norm


def is_compact_card_pdf(full_text_norm: str) -> bool:
    """Faturas mais novas usam fonte pequena e o texto sai sem espaços ("Resumodafatura")."""
    compact = full_text_norm.replace(" ", "")
    return "resumodafatura" in compact and "itau" in compact


# Com fonte pequena, a distância entre palavras é menor que a tolerância padrão (3 pt).
COMPACT_X_TOLERANCE = 1.0

# Com tolerância pequena, alguns números saem quebrados: "605,5 0", "1.565 ,70", "01/1 0".
_SPLIT_DECIMAL = re.compile(r"(\d) ?([.,]) ?(\d)")
_SPLIT_CENTS = re.compile(r"(,\d) (\d)(?!\d)")
_SPLIT_INSTALLMENT = re.compile(r"\b(\d{2}/\d) (\d)\b")


def repair_numbers(line: str) -> str:
    line = _SPLIT_DECIMAL.sub(r"\1\2\3", line)
    line = _SPLIT_CENTS.sub(r"\1\2", line)
    return _SPLIT_INSTALLMENT.sub(r"\1\2", line)


def is_checking_pdf(full_text_norm: str) -> bool:
    return "extrato conta corrente" in full_text_norm and "itau" in full_text_norm


# ------------------------------------------------------------- conta corrente

_ROW = re.compile(rf"^(\d{{2}}/\d{{2}}/\d{{4}})\s+(.*?)\s*(-?{BR_AMOUNT})(?:\s+-?{BR_AMOUNT})?$")
_PIX_QR = re.compile(r"^PAGAMENTO DE PIX QR\s+(.*)$")
_PREFIXES = re.compile(r"^(PIX ENVIADO|PIX RECEBIDO|COMPRA D[ÉE]BITO|PIX QR|TED RECEBIDA|TED ENVIADA)\s+")


def clean_checking_description(raw: str) -> str:
    text = collapse(raw)
    qr = _PIX_QR.match(text)
    if qr:
        # O PDF quebra "PIX QR CODE" em duas colunas: "…QR <nome> CODE <resto do nome>"
        text = "PIX QR " + re.sub(r"\bCODE\b\s*", "", qr.group(1), count=1).strip()
    return _PREFIXES.sub(r"\1 · ", text)


def parse_checking_pdf(pages: list[str]) -> ParsedStatement:
    txs: list[ParsedTransaction] = []
    raw: list[list[str]] = []
    in_body = False
    last_open = False  # a última linha foi um lançamento (pode continuar)

    for page in pages:
        for line in page.splitlines():
            line = line.strip()
            if not line:
                continue
            n = normalize(line)
            if n.startswith("data lancamentos"):
                in_body = True
                last_open = False
                continue
            if n.startswith(("posicao consolidada", "aviso")):
                in_body = False
                continue
            if not in_body:
                continue

            row = _ROW.match(line)
            if row:
                description = row.group(2).strip()
                if not description or normalize(description).startswith("saldo"):
                    last_open = False  # linha de saldo do dia
                    continue
                day = dt.datetime.strptime(row.group(1), "%d/%m/%Y").date()
                txs.append(ParsedTransaction(day, parse_br_amount(row.group(3)), "", "expense"))
                raw.append([description])
                last_open = True
            elif last_open and raw:
                raw[-1].append(line)

    for tx, parts in zip(txs, raw, strict=True):
        full_description = " ".join(parts)
        tx.description = clean_checking_description(full_description)
        tx.kind = checking_kind(full_description, tx.amount)

    if not txs and not in_body:
        raise StatementError("Não encontrei lançamentos no extrato do Itaú.")
    period_start = min((t.date for t in txs), default=None)
    period_end = max((t.date for t in txs), default=None)
    return ParsedStatement("itau", "checking", "pdf", txs, period_start, period_end)


# ------------------------------------------------------------------- cartão

_CARD_ROW = re.compile(
    rf"^(\d{{2}})/(\d{{2}})\s+(.+?)\s*(?:(\d{{2}})/(\d{{2}})\s+)?(-?{BR_AMOUNT})(?:\s+\S{{1,2}})?$"
)
_IOF = re.compile(rf"^Repasse de IOF em R\$\s*({BR_AMOUNT})$")
_ISSUE = re.compile(r"Emiss[ãa]o:\s*(\d{2}/\d{2}/\d{4})")
_DUE = re.compile(r"Vencimento:\s*(\d{2}/\d{2}/\d{4})")


def _parse_date(raw: str) -> dt.date:
    return dt.datetime.strptime(raw, "%d/%m/%Y").date()


def parse_card_pdf(first_page: str, blocks: list[str]) -> ParsedStatement:
    """``blocks``: o texto de cada coluna de cada página, na ordem de leitura
    (página 1 esquerda, página 1 direita, página 2 esquerda…)."""
    issue = _ISSUE.search(first_page) or _DUE.search(first_page)
    if not issue:
        raise StatementError("Não encontrei a data de emissão da fatura do Itaú.")
    closing = _parse_date(issue.group(1))
    period_start = add_months(closing, -1)

    txs: list[ParsedTransaction] = []
    section: str | None = None
    awaiting_category: ParsedTransaction | None = None

    for block in blocks:
        for line in block.splitlines():
            line = repair_numbers(line.strip())
            if not line:
                continue
            n = normalize(line)
            c = n.replace(" ", "")  # títulos com letras espaçadas ("La nça me nt os")

            if c.startswith("pagamentosefetuados"):
                section = "payments"
                continue
            if c.startswith("comprasparceladas") or "proximasfaturas" in c:
                section = None
                continue
            if c.startswith("lancamentosinternacionais"):
                section = "international"
                continue
            if c.startswith("lancamentos") and not re.search(BR_AMOUNT, line):
                section = "purchases"
                continue
            if c.startswith(("encargoscobrados", "limitesdecredito", "novoteto", "fiqueatento")):
                section = None
                continue
            if section is None:
                continue

            iof = _IOF.match(line)
            if iof:
                txs.append(
                    ParsedTransaction(
                        closing, -parse_br_amount(iof.group(1)), "IOF compras internacionais", "expense"
                    )
                )
                continue

            row = _CARD_ROW.match(line)
            if not row:
                if awaiting_category is not None:
                    first_word = n.split(" ")[0] if n else ""
                    awaiting_category.category_hint = ITAU_CATEGORY_HINTS.get(first_word)
                    awaiting_category = None
                continue

            day = date_with_inferred_year(int(row.group(1)), int(row.group(2)), closing)
            description = collapse(row.group(3))
            value = parse_br_amount(row.group(6))
            no = int(row.group(4)) if row.group(4) else None
            total = int(row.group(5)) if row.group(5) else None
            if no is not None and (total is None or no > total or no < 1):
                no = total = None

            if section == "payments":
                tx = ParsedTransaction(day, -value, "Pagamento da fatura", "card_payment")
                awaiting_category = None
            else:
                notes = None
                if no is not None and no > 1:
                    # Parcela de compra antiga: lança no período desta fatura.
                    notes = f"Compra original em {day.strftime('%d/%m/%Y')}"
                    day = max(day, period_start)
                kind = "refund" if value < 0 else "expense"
                tx = ParsedTransaction(day, -value, description, kind, no, total, notes=notes)
                awaiting_category = tx if section == "purchases" else None
            txs.append(tx)

    if not txs:
        raise StatementError("Não encontrei lançamentos na fatura do Itaú.")
    return ParsedStatement("itau", "credit_card", "pdf", txs, period_start, closing)
