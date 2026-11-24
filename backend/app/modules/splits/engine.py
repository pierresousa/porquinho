"""Contas da divisão: quanto cada parte pagou, quanto deve e quem paga quem."""

import uuid
from decimal import ROUND_DOWN, Decimal

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


def split_amount(amount: Decimal, weights: list[tuple[uuid.UUID, int]]) -> dict[uuid.UUID, Decimal]:
    """Divide ``amount`` proporcionalmente aos pesos, em centavos, sem perder nem sobrar centavo."""
    total = sum(w for _, w in weights)
    if total <= 0:
        return {}
    cents = int((amount / CENT).to_integral_value())
    raw = [(pid, Decimal(cents) * w / total) for pid, w in weights]
    base = {pid: int(v.to_integral_value(rounding=ROUND_DOWN)) for pid, v in raw}
    leftover = cents - sum(base.values())
    # Centavos que sobram vão para as maiores frações (empate: ordem de entrada).
    order = sorted(raw, key=lambda item: -(item[1] - int(item[1].to_integral_value(rounding=ROUND_DOWN))))
    for pid, _ in order[:leftover]:
        base[pid] += 1
    return {pid: Decimal(c) * CENT for pid, c in base.items()}


def settle(nets: dict[uuid.UUID, Decimal]) -> list[tuple[uuid.UUID, uuid.UUID, Decimal]]:
    """Menor número de transferências: quem mais deve paga quem mais tem a receber."""
    creditors = sorted(((v, p) for p, v in nets.items() if v > ZERO), reverse=True)
    debtors = sorted(((-v, p) for p, v in nets.items() if v < ZERO), reverse=True)
    out: list[tuple[uuid.UUID, uuid.UUID, Decimal]] = []
    creditors = [[v, p] for v, p in creditors]
    debtors = [[v, p] for v, p in debtors]
    i = j = 0
    while i < len(debtors) and j < len(creditors):
        pay = min(debtors[i][0], creditors[j][0]).quantize(CENT)
        if pay > ZERO:
            out.append((debtors[i][1], creditors[j][1], pay))
        debtors[i][0] -= pay
        creditors[j][0] -= pay
        if debtors[i][0] <= ZERO:
            i += 1
        if creditors[j][0] <= ZERO:
            j += 1
    return out
