"""OFX (Open Financial Exchange) — formato exportado por Itaú, Nubank e outros.

Leitor tolerante: o OFX 1.x é SGML e muitas vezes não fecha as tags.
"""

import datetime as dt
import html
import re
from decimal import Decimal, InvalidOperation

from app.modules.imports.parsing import banks, inter, itau, nubank
from app.modules.imports.parsing.text import checking_kind, collapse, normalize, parse_installment
from app.modules.imports.parsing.types import ParsedStatement, ParsedTransaction, StatementError


def is_ofx(text: str) -> bool:
    head = text[:2000].upper()
    return "OFXHEADER" in head or "<OFX>" in text.upper()


def _tag(block: str, name: str) -> str | None:
    match = re.search(rf"<{name}>([^<\r\n]*)", block, re.IGNORECASE)
    return html.unescape(match.group(1)).strip() if match else None


def _date(raw: str | None) -> dt.date | None:
    if not raw or len(raw) < 8 or not raw[:8].isdigit():
        return None
    return dt.date(int(raw[:4]), int(raw[4:6]), int(raw[6:8]))


def _institution(text: str) -> str:
    bank_id = (_tag(text, "BANKID") or "").lstrip("0")
    org = normalize(_tag(text, "ORG") or "")
    if bank_id == "260" or "nu pagamentos" in org or "nubank" in org:
        return "nubank"
    if bank_id == "341" or "itau" in org:
        return "itau"
    if bank_id == "77" or "intermedium" in org or "banco inter" in org:
        return "inter"
    return banks.institution_from(bank_id, org) or "other"


def parse_ofx(text: str) -> ParsedStatement:
    upper = text.upper()
    statement_kind = "credit_card" if ("<CCSTMTRS>" in upper or "CREDITCARDMSGSRSV1" in upper) else "checking"
    institution = _institution(text)

    txs: list[ParsedTransaction] = []
    for chunk in re.split(r"<STMTTRN>", text, flags=re.IGNORECASE)[1:]:
        block = re.split(r"</STMTTRN>", chunk, flags=re.IGNORECASE)[0]
        day = _date(_tag(block, "DTPOSTED"))
        raw_amount = _tag(block, "TRNAMT")
        if day is None or not raw_amount:
            continue
        try:
            amount = Decimal(raw_amount.replace(",", "."))
        except InvalidOperation as exc:
            raise StatementError(f"Valor inválido no OFX: {raw_amount!r}") from exc
        if amount == 0:
            continue
        raw_description = collapse(_tag(block, "MEMO") or _tag(block, "NAME") or "Lançamento")

        if statement_kind == "credit_card":
            n = normalize(raw_description)
            no, total = parse_installment(raw_description)
            if amount > 0:
                kind = "card_payment" if n.startswith("pagamento") else "refund"
            else:
                kind = "expense"
            description = "Pagamento da fatura" if kind == "card_payment" else raw_description
            tx = ParsedTransaction(day, amount, description, kind, no, total)
        else:
            if institution == "nubank":
                description = nubank.clean_description(raw_description)
            elif institution == "itau":
                description = itau.clean_checking_description(raw_description)
            elif institution == "inter":
                # MEMO 'Pix enviado: "00019 3287 FULANO"' + NAME 'Fulano de Tal' → 'Pix enviado · Fulano de Tal'
                name = collapse(_tag(block, "NAME") or "")
                action = raw_description.split(":")[0].strip() if ":" in raw_description else ""
                description = f"{action} · {name}" if name and action else inter.clean_description(raw_description)
            else:
                description = banks.clean_description(raw_description)
            tx = ParsedTransaction(day, amount, description, checking_kind(raw_description, amount))

        tx.external_id = (_tag(block, "FITID") or "")[:100] or None
        txs.append(tx)

    if not txs and "<STMTTRN>" not in upper:
        raise StatementError("O arquivo OFX não tem lançamentos.")
    statement = ParsedStatement(
        institution,
        statement_kind,
        "ofx",
        txs,
        _date(_tag(text, "DTSTART")),
        _date(_tag(text, "DTEND")),
    )
    if statement_kind == "checking":
        ledger = re.search(r"<LEDGERBAL>(.*?)(?:</LEDGERBAL>|<AVAILBAL>|</STMTRS>|$)", text, flags=re.I | re.S)
        if ledger:
            amount, as_of = _tag(ledger.group(1), "BALAMT"), _date(_tag(ledger.group(1), "DTASOF"))
            try:
                if amount and as_of:
                    statement.balance = (as_of, Decimal(amount.replace(",", ".")))
            except InvalidOperation:
                pass
    return statement
