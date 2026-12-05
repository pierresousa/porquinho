"""Utilitários de texto, valores e datas no padrão brasileiro."""

import datetime as dt
import re
import unicodedata
from decimal import Decimal, InvalidOperation

from app.modules.imports.parsing.types import StatementError

# Valor brasileiro: 1.234,56 (milhar com ponto, decimal com vírgula)
BR_AMOUNT = r"\d{1,3}(?:\.\d{3})*,\d{2}"

MONTHS_PT = {
    "JAN": 1, "FEV": 2, "MAR": 3, "ABR": 4, "MAI": 5, "JUN": 6,
    "JUL": 7, "AGO": 8, "SET": 9, "OUT": 10, "NOV": 11, "DEZ": 12,
}

INSTALLMENT_RE = re.compile(r"\bparcela\s+(\d{1,3})\s*/\s*(\d{1,3})\b", re.IGNORECASE)


def normalize(text: str) -> str:
    """Minúsculas, sem acentos, só letras/números separados por um espaço."""
    decomposed = unicodedata.normalize("NFKD", text)
    no_accents = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^0-9a-z]+", " ", no_accents.lower()).split())


def collapse(text: str) -> str:
    return " ".join(text.split())


def _clean_number(raw: str) -> tuple[bool, str]:
    s = raw.replace("−", "-").replace("R$", "").replace("\xa0", "").replace(" ", "").strip()
    negative = s.startswith("-")
    return negative, s.lstrip("+-")


def parse_br_amount(raw: str) -> Decimal:
    """'1.234,56' / '-R$ 10,00' / '−R$ 475,47' → Decimal com sinal."""
    negative, s = _clean_number(raw)
    try:
        value = Decimal(s.replace(".", "").replace(",", "."))
    except InvalidOperation as exc:
        raise StatementError(f"Valor inválido no extrato: {raw!r}") from exc
    return -value if negative else value


def parse_flex_amount(raw: str) -> Decimal:
    """Aceita tanto '12,55' / '- 475,47' / '1.234,56' quanto '-12.55' / '1234.56'."""
    negative, s = _clean_number(raw)
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif s.count(".") > 1:
        s = s.replace(".", "")
    try:
        value = Decimal(s)
    except InvalidOperation as exc:
        raise StatementError(f"Valor inválido no extrato: {raw!r}") from exc
    return -value if negative else value


def date_with_inferred_year(day: int, month: int, reference: dt.date) -> dt.date:
    """Para datas sem ano (DD/MM): usa o ano da referência, ou o anterior se o
    mês for posterior ao da referência (ex.: compra em dezembro numa fatura de janeiro)."""
    year = reference.year if month <= reference.month else reference.year - 1
    try:
        candidate = dt.date(year, month, day)
    except ValueError:  # 29/02 em ano não bissexto
        return dt.date(year - 1, month, day) if month == 2 and day == 29 else dt.date(year, month, 28)
    if candidate > reference:  # mesmo mês, dia depois do fechamento: é do ano anterior
        candidate = dt.date(year - 1, month, min(day, 28) if month == 2 and day == 29 else day)
    return candidate


def parse_installment(text: str) -> tuple[int | None, int | None]:
    match = INSTALLMENT_RE.search(text)
    if not match:
        return None, None
    no, total = int(match.group(1)), int(match.group(2))
    if 1 <= no <= total:
        return no, total
    return None, None


def add_months(day: dt.date, months: int) -> dt.date:
    month_index = day.month - 1 + months
    year = day.year + month_index // 12
    month = month_index % 12 + 1
    for candidate in (day.day, 30, 29, 28):
        try:
            return dt.date(year, month, candidate)
        except ValueError:
            continue
    raise ValueError("data inválida")


INVESTMENT_RE = re.compile(
    r"\b(aplicacao|aplicacoes|aplic aut|aplic|resgate|resgates|resgatad[oa]|guardad[oa]|guardou|rdb|cdb|"
    r"lci|lca|tesouro|poupanca|caixinha|investimento|investimentos)\b")


def looks_like_investment(text: str) -> bool:
    """Descrição de aplicação ou resgate (CDB, RDB, Tesouro, "dinheiro guardado"…)."""
    return bool(INVESTMENT_RE.search(normalize(text)))


def checking_kind(description: str, amount: Decimal) -> str:
    """Tipo de um lançamento de conta corrente a partir da descrição e do sinal."""
    n = normalize(description)
    if ("pagamento de fatura" in n or "fatura paga" in n or "pagto fatura" in n
            or re.search(r"\b(pagto|pgto|pag|pagamento) (de )?(cartao|fat)\b", n)):
        return "card_payment"
    # Aplicação, resgate, "dinheiro guardado/resgatado": investimento (fora dos totais do mês).
    if INVESTMENT_RE.search(n):
        return "investment"
    if amount > 0 and re.search(r"\b(estorno|devolucao|reembolso)\b", n):
        return "refund"
    return "income" if amount > 0 else "expense"
