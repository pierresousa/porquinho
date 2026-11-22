"""Chave de estabelecimento ("merchant key") e similaridade textual.

A chave remove o que muda entre lançamentos do mesmo lugar (prefixos do banco,
números de pedido, parcelas, sufixos de adquirente) para que "Uber *Trip 123"
e "UBER *TRIP 456" caiam na mesma regra.
"""

import re

from app.modules.imports.parsing.text import normalize

_PREFIXES = (
    "pagamento de pix qr",
    "pix qr",
    "pix enviado",
    "pix recebido",
    "compra debito",
    "compra no debito",
    "transferencia enviada",
    "transferencia recebida",
    "debito automatico da",
    "debito automatico",
    "ted enviada",
    "ted recebida",
    "pagamento de boleto",
)
# Prefixos de adquirentes/gateways e sufixos sem significado.
_NOISE = {
    "dl", "ifd", "mp", "pg", "pb", "ec", "pag", "pp", "br", "ltda", "sa", "me", "eireli",
    "com", "www", "the", "de", "da", "do", "das", "dos", "e",
}
# Primeiros tokens genéricos demais para virar regra "contém".
GENERIC_TOKENS = {
    "pagamento", "compra", "compras", "transferencia", "debito", "credito", "boleto", "loja",
    "lojas", "comercial", "comercio", "mercado", "servicos", "pix", "sao", "santo", "santa",
}
_LONG_NUMBER = re.compile(r"^\d{4,}\w*$")
_PARCEL = re.compile(r"\bparcela \d+ \d+\b")

MAX_TOKENS = 4


def merchant_key(description: str) -> str:
    text = _PARCEL.sub(" ", normalize(description))
    for prefix in _PREFIXES:
        if text == prefix:
            return ""
        if text.startswith(prefix + " "):
            text = text[len(prefix) + 1 :]
            break
    tokens: list[str] = []
    for token in text.split():
        if token in _NOISE or _LONG_NUMBER.match(token) or len(token) == 1:
            continue
        if token not in tokens:
            tokens.append(token)
        if len(tokens) == MAX_TOKENS:
            break
    return " ".join(tokens)


def first_token(key: str) -> str | None:
    token = key.split(" ", 1)[0] if key else ""
    if len(token) < 4 or token in GENERIC_TOKENS or token.isdigit():
        return None
    return token


def _trigrams(text: str) -> set[str]:
    padded = f"  {text} "
    return {padded[i : i + 3] for i in range(len(padded) - 2)}


def similarity(a: str, b: str) -> float:
    """Similaridade de trigramas (Jaccard), 0..1 — mesma ideia do pg_trgm."""
    if not a or not b:
        return 0.0
    ta, tb = _trigrams(a), _trigrams(b)
    return len(ta & tb) / len(ta | tb)
