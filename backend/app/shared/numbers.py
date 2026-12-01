from decimal import Decimal


def clean(value: Decimal) -> Decimal:
    """Tira zeros à direita sem virar notação científica: 40.00 → 40 (e não 4E+1)."""
    normalized = value.normalize()
    return normalized.quantize(Decimal(1)) if normalized.as_tuple().exponent > 0 else normalized


def br(value: Decimal) -> str:
    """Número para texto em português: 40 → "40", 12.5 → "12,5"."""
    return format(clean(value), "f").replace(".", ",")
