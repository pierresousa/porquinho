"""Converte contas e lançamentos do Pluggy para o formato dos extratos importados (puro, sem banco)."""

import datetime as dt
import re
from decimal import Decimal, InvalidOperation
from typing import Any

from app.modules.imports.parsing.banks import clean_description
from app.modules.imports.parsing.text import checking_kind, collapse, normalize, parse_installment
from app.modules.imports.parsing.types import ParsedTransaction

BRT = dt.timezone(dt.timedelta(hours=-3))  # o Brasil não tem horário de verão desde 2019

INSTITUTION_HINTS = [
    (r"\bnu ?bank\b|\bnu pagamentos\b|\bnubank\b", "nubank"),
    (r"\bitau\b|\bitaucard\b", "itau"),
    (r"\binter\b|\bbanco inter\b", "inter"),
    (r"\bbradesco\b", "bradesco"),
    (r"\bbanco do brasil\b|\bbb\b|\bourocard\b", "bb"),
    (r"\bsantander\b", "santander"),
    (r"\bc6\b", "c6"),
    (r"\bsicoob\b|\bbancoob\b", "sicoob"),
    (r"\bcaixa\b|\bcef\b", "caixa"),
]


def today_brt() -> dt.date:
    return dt.datetime.now(BRT).date()


def institution_of(*texts: str | None) -> str:
    n = normalize(" ".join(t for t in texts if t))
    for pattern, inst in INSTITUTION_HINTS:
        if re.search(pattern, n):
            return inst
    return "other"


def account_type(pluggy_type: str) -> str:
    return "credit_card" if pluggy_type == "CREDIT" else "checking"


def local_date(value: str) -> dt.date | None:
    """Datas do Pluggy vêm em UTC. Meia-noite exata é só a data; com horário, vale o de Brasília."""
    try:
        moment = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None
    if moment.tzinfo is None:
        return moment.date()
    utc = moment.astimezone(dt.UTC)
    if (utc.hour, utc.minute, utc.second, utc.microsecond) == (0, 0, 0, 0):
        return utc.date()
    return utc.astimezone(BRT).date()


def _amount(tx: dict[str, Any]) -> Decimal | None:
    raw = tx.get("amount")
    if tx.get("currencyCode") not in (None, "BRL") and tx.get("amountInAccountCurrency") is not None:
        raw = tx.get("amountInAccountCurrency")
    try:
        return Decimal(str(raw)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError, TypeError):
        return None


def transactions(kind: str, raw: list[dict[str, Any]]) -> list[ParsedTransaction]:
    """``kind`` é BANK ou CREDIT.

    Conta: só lançamentos efetivados (POSTED). Cartão: também os pendentes (PENDING), que são as
    compras da fatura aberta — no Open Finance elas só viram POSTED quando a fatura fecha.
    """
    out: list[ParsedTransaction] = []
    for tx in raw:
        allowed = ("POSTED", "PENDING") if kind == "CREDIT" else ("POSTED",)
        if tx.get("status") and tx.get("status") not in allowed:
            continue
        day = local_date(str(tx.get("date") or ""))
        value = _amount(tx)
        if day is None or value is None or value == 0:
            continue
        description = collapse(str(tx.get("description") or tx.get("descriptionRaw") or "Lançamento"))[:500]
        # providerId é o id do próprio banco e não muda quando a fatura fecha (o id do Pluggy pode mudar).
        own_id = str(tx.get("id") or "")[:100] or None
        provider_id = f"p:{tx['providerId']}"[:100] if tx.get("providerId") else None
        external_id = provider_id or own_id
        alt_ids = tuple(i for i in (provider_id, own_id) if i)
        if kind == "CREDIT":
            # Cartão: positivo = compra (aumenta a fatura); negativo = pagamento ou estorno.
            meta = tx.get("creditCardMetadata") or {}
            no, total = meta.get("installmentNumber"), meta.get("totalInstallments")
            if not (isinstance(no, int) and isinstance(total, int) and 1 <= no <= total and total > 1):
                no, total = parse_installment(description)
            if value > 0:
                out.append(ParsedTransaction(day, -value, description, "expense", no, total, external_id,
                                             alt_ids=alt_ids))
            else:
                n = normalize(description)
                if re.search(r"\b(pagamento|pagto|pgto)\b", n):
                    out.append(ParsedTransaction(day, -value, "Pagamento da fatura", "card_payment",
                                                 external_id=external_id, alt_ids=alt_ids))
                else:
                    out.append(ParsedTransaction(day, -value, description, "refund", no, total, external_id,
                                                 alt_ids=alt_ids))
        else:
            # Conta: a direção vem do campo type (DEBIT = saída), não do sinal.
            direction = tx.get("type")
            signed = -abs(value) if direction == "DEBIT" else abs(value) if direction == "CREDIT" else value
            text = clean_description(description)
            out.append(ParsedTransaction(day, signed, text, checking_kind(text, signed), external_id=external_id,
                                         alt_ids=alt_ids))
    out.sort(key=lambda t: (t.date, t.external_id or ""))
    return out


def last4(value: Any) -> str | None:
    digits = re.sub(r"\D", "", str(value or ""))
    return digits[-4:] or None
