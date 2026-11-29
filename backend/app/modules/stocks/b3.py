"""Leitura das planilhas da Área do Investidor da B3 (em memória).

- Extrato → Negociação: cada compra/venda executada (data, C/V, código, quantidade, preço).
  O código do mercado fracionário vem com "F" no fim (PETR4F) e vira PETR4.
- Extrato → Movimentação: proventos creditados (dividendo, JCP, rendimento), desdobramentos
  e bonificações. Liquidações e transferências repetem as negociações e são ignoradas.

Aceita .xlsx e também .csv (separador ; ou ,), para quem salvou a planilha como texto.
"""

import csv
import datetime as dt
import io
import re
import unicodedata
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

ZERO = Decimal("0")


class B3FormatError(ValueError):
    pass


@dataclass
class B3Trade:
    date: dt.date
    side: str  # buy | sell
    ticker: str
    quantity: Decimal
    price: Decimal


@dataclass
class B3Income:
    date: dt.date
    kind: str  # dividendo | jcp | rendimento
    ticker: str
    amount: Decimal


@dataclass
class B3Event:
    date: dt.date
    kind: str  # desdobro | bonificacao
    ticker: str
    quantity: Decimal  # ações recebidas
    price: Decimal  # custo unitário atribuído (bonificação)


@dataclass
class B3File:
    kind: str  # negociacao | movimentacao
    trades: list[B3Trade] = field(default_factory=list)
    incomes: list[B3Income] = field(default_factory=list)
    events: list[B3Event] = field(default_factory=list)
    ignored: dict[str, int] = field(default_factory=dict)


def _norm(text: object) -> str:
    s = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def _rows(data: bytes) -> list[list[object]]:
    if data[:2] == b"PK":
        try:
            import openpyxl
        except ImportError as exc:  # pragma: no cover
            raise B3FormatError("Leitura de .xlsx indisponível no servidor.") from exc
        try:
            wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        except Exception as exc:
            raise B3FormatError("Não consegui abrir a planilha.") from exc
        rows = [list(r) for r in wb.worksheets[0].iter_rows(values_only=True)]
        wb.close()
        return rows
    for enc in ("utf-8-sig", "latin-1"):
        try:
            text = data.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:  # pragma: no cover
        raise B3FormatError("Arquivo ilegível.")
    delim = ";" if text.count(";") > text.count(",") else ","
    return [list(r) for r in csv.reader(io.StringIO(text), delimiter=delim)]


def _num(value: object) -> Decimal | None:
    if value is None:
        return None
    if isinstance(value, int | float | Decimal):
        return Decimal(str(value))
    s = str(value).replace("R$", "").replace(" ", "").strip()
    if s in ("", "-"):
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def _date(value: object) -> dt.date | None:
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    m = re.match(r"(\d{2})/(\d{2})/(\d{4})", str(value or "").strip())
    return dt.date(int(m[3]), int(m[2]), int(m[1])) if m else None


def _ticker(value: object) -> str:
    code = str(value or "").strip().upper().split(" - ")[0].strip()
    code = code.split()[0] if code else ""
    if re.fullmatch(r"[A-Z0-9]{4}\d{1,2}F", code):
        code = code[:-1]
    return code


INCOME_KINDS = {
    "dividendo": "dividendo",
    "juros sobre capital proprio": "jcp",
    "rendimento": "rendimento",
}


def parse(data: bytes) -> B3File:
    rows = [r for r in _rows(data) if any(c not in (None, "") for c in r)]
    if not rows:
        raise B3FormatError("Planilha vazia.")
    header = [_norm(c) for c in rows[0]]

    def col(*names: str) -> int:
        for n in names:
            if n in header:
                return header.index(n)
        raise B3FormatError("Esta planilha não parece ser da Área do Investidor da B3.")

    body = rows[1:]
    if "tipo de movimentacao" in header and "codigo de negociacao" in header:
        out = B3File("negociacao")
        c_date, c_side, c_code = col("data do negocio"), col("tipo de movimentacao"), col("codigo de negociacao")
        c_qty, c_price = col("quantidade"), col("preco")
        for r in body:
            date, side, code = _date(r[c_date]), _norm(r[c_side]), _ticker(r[c_code])
            qty, price = _num(r[c_qty]), _num(r[c_price])
            if not date or not code or not qty or price is None or side not in ("compra", "venda"):
                out.ignored["linha incompleta"] = out.ignored.get("linha incompleta", 0) + 1
                continue
            out.trades.append(B3Trade(date, "buy" if side == "compra" else "sell", code, qty, price))
        return out

    if "movimentacao" in header and "produto" in header:
        out = B3File("movimentacao")
        c_io, c_date, c_mov, c_prod = col("entrada/saida"), col("data"), col("movimentacao"), col("produto")
        c_qty, c_price, c_value = col("quantidade"), col("preco unitario"), col("valor da operacao")
        for r in body:
            date, mov, code = _date(r[c_date]), _norm(r[c_mov]), _ticker(r[c_prod])
            credit = _norm(r[c_io]).startswith("credito")
            qty, price, value = _num(r[c_qty]), _num(r[c_price]), _num(r[c_value])
            if not date or not code:
                continue
            if mov in INCOME_KINDS and credit and value:
                out.incomes.append(B3Income(date, INCOME_KINDS[mov], code, value))
            elif mov == "desdobro" and credit and qty:
                out.events.append(B3Event(date, "desdobro", code, qty, ZERO))
            elif mov == "bonificacao em ativos" and credit and qty:
                out.events.append(B3Event(date, "bonificacao", code, qty, price or ZERO))
            else:
                label = str(r[c_mov] or "?").strip()
                out.ignored[label] = out.ignored.get(label, 0) + 1
        return out

    raise B3FormatError(
        "Esta planilha não parece ser da Área do Investidor da B3. Use Extrato → Negociação ou Movimentação."
    )
