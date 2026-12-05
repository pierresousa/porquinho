"""Análise gráfica automatizada do Bitcoin.

Ferramentas analíticas clássicas — **não são recomendação financeira**:

- Médias móveis de 50 e 200 dias e de 200 semanas (fundo histórico de ciclos).
- Mayer Multiple = preço ÷ média de 200 dias. Abaixo de 0,8 marcou zonas de
  acumulação; acima de 2,4, euforia.
- Pi Cycle Top: média de 111 dias cruzando para cima 2× a média de 350 dias
  coincidiu com topos de ciclo.
- Máxima histórica, queda desde a máxima e topos/fundos locais (pivôs).
- Fase do ciclo pelo calendário do halving (padrão histórico de ~4 anos).
"""

import datetime as dt
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.crypto import pricing
from app.modules.crypto.http import new_client
from app.modules.crypto.models import MarketPrice

BTC_START = dt.date(2015, 7, 21)  # início do histórico diário da Coinbase (BTC-USD)
HALVINGS = [dt.date(2012, 11, 28), dt.date(2016, 7, 9), dt.date(2020, 5, 11), dt.date(2024, 4, 19)]
NEXT_HALVING_ESTIMATE = dt.date(2028, 4, 15)  # ~210 mil blocos × 10 min; data aproximada

MAYER_BUY = 0.8
MAYER_SELL = 2.4
MAYER_HOT = 1.8
PIVOT_WINDOW = 90  # dias para cada lado
EPISODE_GAP = 30  # dias para juntar sinais próximos num só marcador
RANGES = {"1y": 365, "2y": 730, "4y": 1461, "all": None}

DISCLAIMER = (
    "Indicadores técnicos são ferramentas analíticas baseadas em padrões históricos. "
    "Não constituem recomendação de compra ou venda. Ciclos passados não garantem resultados futuros."
)

PHASES = {
    "alta": ("Alta (expansão)", "Primeiros ~12 meses após o halving: historicamente, período de valorização."),
    "distribuicao": ("Distribuição (topo)", "Entre ~12 e 18 meses após o halving: historicamente, onde se formaram os topos de ciclo."),
    "baixa": ("Baixa", "Entre ~18 e 30 meses após o halving: historicamente, correções longas (−70% a −85%)."),
    "acumulacao": ("Acumulação", "De ~30 meses após o halving até o próximo: historicamente, fundos e lateralização."),
}


# ---------------------------------------------------------------- cálculo puro


def sma(values: list[float], window: int) -> list[float | None]:
    out: list[float | None] = []
    total = 0.0
    for i, v in enumerate(values):
        total += v
        if i >= window:
            total -= values[i - window]
        out.append(total / window if i >= window - 1 else None)
    return out


def weekly_sma(days: list[dt.date], closes: list[float], weeks: int = 200) -> list[float | None]:
    """Média das últimas ``weeks`` semanas, usando o fechamento da semana (a semana corrente
    entra com o fechamento do próprio dia)."""
    out: list[float | None] = []
    completed: list[float] = []
    running = 0.0
    current_week = None
    last_close = None
    for day, close in zip(days, closes, strict=True):
        week = day.isocalendar()[:2]
        if current_week is not None and week != current_week:
            completed.append(last_close)
            running += last_close
            if len(completed) > weeks - 1:
                running -= completed[-weeks]
        current_week, last_close = week, close
        out.append((running + close) / weeks if len(completed) >= weeks - 1 else None)
    return out


def months_since(day: dt.date, since: dt.date) -> float:
    return (day - since).days / 30.44


def cycle_phase(today: dt.date) -> dict:
    last = max(h for h in HALVINGS if h <= today)
    months = months_since(today, last)
    if months < 12:
        key = "alta"
    elif months < 18:
        key = "distribuicao"
    elif months < 30:
        key = "baixa"
    else:
        key = "acumulacao"
    label, description = PHASES[key]
    return {
        "key": key,
        "label": label,
        "description": description,
        "months_since_halving": round(months, 1),
        "last_halving": last,
        "next_halving_estimate": NEXT_HALVING_ESTIMATE,
        "days_to_next_halving": max((NEXT_HALVING_ESTIMATE - today).days, 0),
    }


def zone_for(close: float, sma200: float | None, wma200: float | None, pi_recent: bool) -> dict:
    mayer = close / sma200 if sma200 else None
    reasons: list[str] = []
    below_wma = wma200 is not None and close <= wma200
    cheap = mayer is not None and mayer < MAYER_BUY
    if below_wma:
        reasons.append("Preço abaixo da média de 200 semanas — historicamente, região de fundo de ciclo.")
    if cheap:
        reasons.append(f"Mayer Multiple {mayer:.2f} (< {MAYER_BUY}) — preço bem abaixo da média de 200 dias.")
    if below_wma or cheap:
        key = "compra_forte" if below_wma and cheap else "compra"
    elif (mayer is not None and mayer > MAYER_SELL) or pi_recent:
        key = "venda"
        if mayer is not None and mayer > MAYER_SELL:
            reasons.append(f"Mayer Multiple {mayer:.2f} (> {MAYER_SELL}) — euforia histórica.")
        if pi_recent:
            reasons.append("Pi Cycle Top cruzou nos últimos 30 dias — sinal que coincidiu com topos de ciclo.")
    elif mayer is not None and mayer > MAYER_HOT:
        key = "atencao"
        reasons.append(f"Mayer Multiple {mayer:.2f} — mercado aquecido (acima de {MAYER_HOT}).")
    else:
        key = "neutra"
        if mayer is not None:
            reasons.append(f"Mayer Multiple {mayer:.2f} — dentro da faixa histórica normal ({MAYER_BUY}–{MAYER_HOT}).")
    labels = {
        "compra_forte": "Zona de compra forte",
        "compra": "Zona de compra",
        "neutra": "Zona neutra",
        "atencao": "Atenção: mercado aquecido",
        "venda": "Zona de venda",
    }
    return {"key": key, "label": labels[key], "reasons": reasons, "mayer": round(mayer, 3) if mayer else None}


@dataclass
class Series:
    days: list[dt.date]
    closes: list[float]


def compute(series: Series, today: dt.date) -> dict:
    days, closes = series.days, series.closes
    s50, s111, s200, s350 = sma(closes, 50), sma(closes, 111), sma(closes, 200), sma(closes, 350)
    w200 = weekly_sma(days, closes)

    markers: list[dict] = []

    # Pi Cycle Top (cruzamento para cima)
    pi_days: list[dt.date] = []
    for i in range(1, len(days)):
        a0, b0, a1, b1 = s111[i - 1], s350[i - 1], s111[i], s350[i]
        if None not in (a0, b0, a1, b1) and a0 <= 2 * b0 and a1 > 2 * b1:
            pi_days.append(days[i])
            markers.append({"date": days[i], "kind": "pi_top", "label": "Pi Cycle"})

    # Episódios de compra/venda (primeiro dia de cada sequência)
    def episodes(flags: list[bool]) -> list[int]:
        starts, last_true = [], None
        for i, flag in enumerate(flags):
            if flag:
                if last_true is None or i - last_true > EPISODE_GAP:
                    starts.append(i)
                last_true = i
        return starts

    buy_flags = [
        (s200[i] is not None and closes[i] / s200[i] < MAYER_BUY) or (w200[i] is not None and closes[i] <= w200[i])
        for i in range(len(days))
    ]
    sell_flags = [s200[i] is not None and closes[i] / s200[i] > MAYER_SELL for i in range(len(days))]
    markers += [{"date": days[i], "kind": "buy", "label": "Compra"} for i in episodes(buy_flags)]
    markers += [{"date": days[i], "kind": "sell", "label": "Venda"} for i in episodes(sell_flags)]

    # Topos e fundos locais
    for i in range(len(days)):
        lo, hi = max(0, i - PIVOT_WINDOW), min(len(days), i + PIVOT_WINDOW + 1)
        if hi - i <= PIVOT_WINDOW // 3:
            continue  # pivô ainda não confirmado (muito perto do fim)
        window = closes[lo:hi]
        if closes[i] == max(window):
            markers.append({"date": days[i], "kind": "high", "label": "Topo"})
        elif closes[i] == min(window):
            markers.append({"date": days[i], "kind": "low", "label": "Fundo"})

    markers += [{"date": h, "kind": "halving", "label": "Halving"} for h in HALVINGS if days and h >= days[0]]

    # Máxima histórica e queda
    ath, ath_day = 0.0, days[0] if days else None
    for day, close in zip(days, closes, strict=True):
        if close > ath:
            ath, ath_day = close, day

    last = len(days) - 1
    close = closes[last]
    pi_recent = any((days[last] - d).days <= 30 for d in pi_days)
    zone = zone_for(close, s200[last], w200[last], pi_recent)
    pi_ratio = s111[last] / (2 * s350[last]) if s111[last] and s350[last] else None

    return {
        "as_of": days[last],
        "price": close,
        "change_1d": close / closes[last - 1] - 1 if last >= 1 else None,
        "ath": ath,
        "ath_date": ath_day,
        "drawdown": close / ath - 1 if ath else None,
        "sma50": s50[last],
        "sma200": s200[last],
        "wma200": w200[last],
        "mayer": zone["mayer"],
        "pi_ratio": round(pi_ratio, 3) if pi_ratio else None,
        "phase": cycle_phase(today),
        "zone": {k: zone[k] for k in ("key", "label", "reasons")},
        "levels": {
            "buy_mayer": s200[last] * MAYER_BUY if s200[last] else None,
            "sell_mayer": s200[last] * MAYER_SELL if s200[last] else None,
            "wma200": w200[last],
        },
        "points": [
            {"date": d, "close": c, "sma50": a, "sma200": b, "wma200": w}
            for d, c, a, b, w in zip(days, closes, s50, s200, w200, strict=True)
        ],
        "markers": sorted(markers, key=lambda m: m["date"]),
    }


# ------------------------------------------------------------- dados (banco)


async def ensure_history(session: AsyncSession, today: dt.date | None = None) -> Series:
    """Garante o histórico diário do BTC em USD até ontem (busca só o que faltar)."""
    today = today or dt.datetime.now(dt.UTC).date()
    yesterday = today - dt.timedelta(days=1)

    async def load() -> list[tuple[dt.date, Decimal]]:
        rows = await session.execute(
            select(MarketPrice.day, MarketPrice.close_usd)
            .where(MarketPrice.symbol == "BTC", MarketPrice.day >= BTC_START, MarketPrice.day <= yesterday)
            .order_by(MarketPrice.day)
        )
        return list(rows.all())

    rows = await load()
    expected = (yesterday - BTC_START).days + 1
    if len(rows) < expected * 0.9:
        start = BTC_START  # primeira vez: histórico completo (~14 requisições)
    elif rows and rows[-1][0] < yesterday:
        start = rows[-1][0] + dt.timedelta(days=1)
    else:
        start = None

    if start is not None:
        async with new_client() as client:
            fetched = await pricing.coinbase_daily(client, "BTC-USD", start, yesterday)
        if fetched:
            stmt = pg_insert(MarketPrice).values(
                [
                    {"symbol": "BTC", "day": d, "close_usd": c, "high_usd": h, "low_usd": lo, "source": "coinbase"}
                    for d, (c, h, lo) in fetched.items()
                ]
            )
            await session.execute(stmt.on_conflict_do_nothing(index_elements=["symbol", "day"]))
            await session.commit()
            rows = await load()

    return Series([d for d, _ in rows], [float(c) for _, c in rows])


async def live_price(session: AsyncSession, currency: str) -> float | None:
    """Cotação de agora do BTC (cache de 60 s, com fontes de reserva). None se nenhuma responder."""
    try:
        async with new_client() as client:
            quotes = await pricing.current_prices(client, {"BTC"}, session)
    except Exception:  # noqa: BLE001 — a análise funciona sem o preço do dia
        return None
    usd, brl = quotes.get("BTC", (None, None))
    value = brl if currency == "brl" else usd
    return float(value) if value is not None else None


async def to_brl(session: AsyncSession, series: Series) -> Series:
    async with new_client() as client:
        fx = await pricing.usd_brl(session, client, set(series.days))
    await session.commit()
    days, closes = [], []
    for day, close in zip(series.days, series.closes, strict=True):
        rate = fx.get(day)
        if rate is not None:
            days.append(day)
            closes.append(close * float(rate))
    return Series(days, closes)


def trim(result: dict, range_key: str) -> dict:
    span = RANGES.get(range_key)
    if span is None or not result["points"]:
        return result
    start = result["as_of"] - dt.timedelta(days=span)
    result["points"] = [p for p in result["points"] if p["date"] >= start]
    result["markers"] = [m for m in result["markers"] if m["date"] >= start]
    return result
