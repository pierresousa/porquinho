"""Outros bancos (Bradesco, Banco do Brasil, Santander, C6, Sicoob, Caixa).

Todos exportam OFX da conta corrente (e a maioria do cartão); o leitor OFX genérico faz o
trabalho e aqui ficam só a identificação do banco e a limpeza das descrições.
O C6 também exporta a fatura do cartão em CSV, lida aqui.
"""

import calendar
import csv
import datetime as dt
import io
import re

from app.modules.imports.parsing.text import collapse, normalize, parse_flex_amount
from app.modules.imports.parsing.types import ParsedStatement, ParsedTransaction, StatementError

# Código do banco (COMPE) → instituição
BANK_CODES = {"237": "bradesco", "1": "bb", "33": "santander", "336": "c6", "756": "sicoob", "104": "caixa"}
ORG_HINTS = {
    "bradesco": "bradesco", "banco do brasil": "bb", "santander": "santander", "c6": "c6",
    "sicoob": "sicoob", "bancoob": "sicoob", "caixa": "caixa", "cef": "caixa",
}


def institution_from(bank_id: str, org: str) -> str | None:
    if bank_id in BANK_CODES:
        return BANK_CODES[bank_id]
    for hint, inst in ORG_HINTS.items():
        if re.search(rf"\b{hint}\b", org):
            return inst
    return None


_NOISE = [
    r"\b\d{2}/\d{2}(?:/\d{2,4})?\b",  # datas soltas no histórico
    r"\b\d{2}:\d{2}(?::\d{2})?\b",  # horas
    r"\b(?:doc|docto|documento|nr|n[ºo°]|aut|autenticacao|controle)[:.]?\s*\d+\b",
    r"\b\d{6,}\b",  # números de documento/conta longos
]


def clean_description(raw: str) -> str:
    """'PIX ENVIADO 12/10 08:15 JOAO DA SILVA DOC 123456' → 'PIX ENVIADO JOAO DA SILVA'."""
    s = raw
    for pattern in _NOISE:
        s = re.sub(pattern, " ", s, flags=re.IGNORECASE)
    s = collapse(re.sub(r"\s*[-–|]\s*(?=[-–|]|$)", " ", s)).strip(" -–|:")
    return s or collapse(raw)


# ---------------------------------------------------------------- C6: fatura em CSV

def is_c6_card_csv(header: str) -> bool:
    n = normalize(header)
    return "data de compra" in n and "final do cartao" in n and "valor em r" in n


def _shift(day: dt.date, months: int) -> dt.date:
    m = day.month - 1 + months
    y, m = day.year + m // 12, m % 12 + 1
    return dt.date(y, m, min(day.day, calendar.monthrange(y, m)[1]))


def parse_c6_card_csv(text: str) -> ParsedStatement:
    delim = ";" if text.splitlines()[0].count(";") >= text.splitlines()[0].count(",") else ","
    reader = csv.reader(io.StringIO(text), delimiter=delim)
    header = [normalize(h) for h in next(reader)]

    def col(name: str) -> int:
        for i, h in enumerate(header):
            if h.startswith(name):
                return i
        raise StatementError("CSV do C6 sem a coluna esperada.")

    c_date, c_desc, c_inst, c_value = col("data de compra"), col("descricao"), col("parcela"), col("valor em r")
    txs = []
    for row in reader:
        if len(row) <= max(c_date, c_desc, c_inst, c_value) or not row[c_date].strip():
            continue
        m = re.match(r"(\d{2})/(\d{2})/(\d{4})", row[c_date].strip())
        if not m:
            continue
        day = dt.date(int(m[3]), int(m[2]), int(m[1]))
        value = parse_flex_amount(row[c_value])
        if value == 0:
            continue
        desc = collapse(row[c_desc])
        no = total = None
        inst = re.match(r"(\d+)\s*/\s*(\d+)", row[c_inst].strip())
        if inst and 1 <= int(inst[1]) <= int(inst[2]) and int(inst[2]) > 1:
            no, total = int(inst[1]), int(inst[2])
            day = _shift(day, no - 1)  # o C6 informa a data da compra original
        if value > 0:
            tx = ParsedTransaction(day, -value, desc, "expense", no, total)
        else:
            n = normalize(desc)
            kind = "card_payment" if ("pagamento" in n or "inclusao de pagamento" in n) else "refund"
            tx = ParsedTransaction(day, -value, "Pagamento da fatura" if kind == "card_payment" else desc, kind)
        txs.append(tx)
    if not txs:
        raise StatementError("A fatura do C6 não tem lançamentos.")
    dates = [t.date for t in txs]
    return ParsedStatement("c6", "credit_card", "csv", txs, min(dates), max(dates))
