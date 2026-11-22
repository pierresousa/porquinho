"""Cotações (com cache no banco).

- Histórico diário em USD: Coinbase Exchange (BTC, ETH, POL — desde 2015);
  CoinGecko como reserva (o plano grátis só tem os últimos 365 dias).
- Dólar → real: PTAX de venda do Banco Central (série SGS 1), dia útil anterior
  quando o dia não tem cotação (fim de semana/feriado).
- Cotação atual: CoinGecko /simple/price (cache de 60 s em memória).
"""

import asyncio
import datetime as dt
import logging
import time
from decimal import Decimal

import httpx
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.crypto.chains import PRICE_SOURCES, STABLE
from app.modules.crypto.models import FxRate, MarketPrice

logger = logging.getLogger(__name__)

COINBASE_URL = "https://api.exchange.coinbase.com/products/{product}/candles"
COINGECKO_URL = "https://api.coingecko.com/api/v3"
BCB_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.1/dados"
COINBASE_MAX_CANDLES = 300
COINGECKO_FREE_DAYS = 360
FX_LOOKBACK_DAYS = 7
THROTTLE_SECONDS = 0.3


def _today() -> dt.date:
    return dt.datetime.now(dt.UTC).date()


async def _pause() -> None:
    if THROTTLE_SECONDS:
        await asyncio.sleep(THROTTLE_SECONDS)


def _coingecko_headers() -> dict[str, str]:
    key = get_settings().coingecko_api_key
    return {"x-cg-demo-api-key": key} if key else {}


# --------------------------------------------------------------- histórico


async def coinbase_daily(client: httpx.AsyncClient, product: str, start: dt.date, end: dt.date) -> dict:
    """{dia: (fechamento, máxima, mínima)} em USD."""
    result: dict[dt.date, tuple[Decimal, Decimal, Decimal]] = {}
    cursor = start
    while cursor <= end:
        chunk_end = min(cursor + dt.timedelta(days=COINBASE_MAX_CANDLES - 1), end)
        params = {
            "granularity": 86400,
            "start": f"{cursor.isoformat()}T00:00:00Z",
            "end": f"{(chunk_end + dt.timedelta(days=1)).isoformat()}T00:00:00Z",
        }
        try:
            resp = await client.get(COINBASE_URL.format(product=product), params=params)
            resp.raise_for_status()
            for time_s, low, high, _open, close, _vol in resp.json():
                day = dt.datetime.fromtimestamp(int(time_s), dt.UTC).date()
                result[day] = (Decimal(str(close)), Decimal(str(high)), Decimal(str(low)))
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            logger.warning("Coinbase %s falhou: %s", product, type(exc).__name__)
            break
        cursor = chunk_end + dt.timedelta(days=1)
        await _pause()
    return result


async def coingecko_daily(client: httpx.AsyncClient, coin_id: str, start: dt.date, end: dt.date) -> dict:
    begin = dt.datetime.combine(start, dt.time(), dt.UTC)
    finish = dt.datetime.combine(end + dt.timedelta(days=1), dt.time(), dt.UTC)
    try:
        resp = await client.get(
            f"{COINGECKO_URL}/coins/{coin_id}/market_chart/range",
            params={"vs_currency": "usd", "from": int(begin.timestamp()), "to": int(finish.timestamp())},
            headers=_coingecko_headers(),
        )
        resp.raise_for_status()
        prices = resp.json().get("prices", [])
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("CoinGecko %s falhou: %s", coin_id, type(exc).__name__)
        return {}
    result: dict[dt.date, tuple[Decimal, None, None]] = {}
    for ms, price in prices:
        day = dt.datetime.fromtimestamp(ms / 1000, dt.UTC).date()
        result[day] = (Decimal(str(price)), None, None)  # último ponto do dia
    return result


async def daily_usd(
    session: AsyncSession, client: httpx.AsyncClient, symbol: str, days: set[dt.date]
) -> dict[dt.date, Decimal]:
    """Fechamento em USD para cada dia pedido (busca e guarda o que faltar)."""
    if not days:
        return {}
    if symbol == STABLE:
        return {d: Decimal("1") for d in days}
    rows = await session.execute(
        select(MarketPrice.day, MarketPrice.close_usd).where(MarketPrice.symbol == symbol, MarketPrice.day.in_(days))
    )
    known = {day: close for day, close in rows}
    missing = sorted(days - known.keys())
    if not missing or symbol not in PRICE_SOURCES:
        return known

    product, coin_id = PRICE_SOURCES[symbol]
    fetched: dict[dt.date, tuple] = {}
    source = "coinbase"
    if product:
        fetched = await coinbase_daily(client, product, missing[0], missing[-1])
    still = [d for d in missing if d not in fetched and d >= _today() - dt.timedelta(days=COINGECKO_FREE_DAYS)]
    if still:
        extra = await coingecko_daily(client, coin_id, still[0], still[-1])
        if extra and not fetched:
            source = "coingecko"
        fetched.update({d: v for d, v in extra.items() if d not in fetched})

    if fetched:
        stmt = pg_insert(MarketPrice).values(
            [
                {"symbol": symbol, "day": day, "close_usd": close, "high_usd": high, "low_usd": low, "source": source}
                for day, (close, high, low) in fetched.items()
            ]
        )
        await session.execute(stmt.on_conflict_do_nothing(index_elements=["symbol", "day"]))
    known.update({d: v[0] for d, v in fetched.items() if d in days})
    return known


async def _bcb_range(client: httpx.AsyncClient, start: dt.date, end: dt.date) -> dict[dt.date, Decimal]:
    try:
        resp = await client.get(
            BCB_URL,
            params={"formato": "json", "dataInicial": start.strftime("%d/%m/%Y"), "dataFinal": end.strftime("%d/%m/%Y")},
        )
        resp.raise_for_status()
        rows = resp.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("BCB PTAX falhou: %s", type(exc).__name__)
        return {}
    result = {}
    for row in rows:
        day = dt.datetime.strptime(row["data"], "%d/%m/%Y").date()
        result[day] = Decimal(str(row["valor"]).replace(",", "."))
    return result


async def usd_brl(session: AsyncSession, client: httpx.AsyncClient, days: set[dt.date]) -> dict[dt.date, Decimal]:
    """PTAX do dia ou do último dia útil anterior (até 7 dias)."""
    if not days:
        return {}
    first = min(days) - dt.timedelta(days=FX_LOOKBACK_DAYS)
    last = max(days)

    async def load() -> dict[dt.date, Decimal]:
        rows = await session.execute(select(FxRate.day, FxRate.usd_brl).where(FxRate.day >= first, FxRate.day <= last))
        return {d: r for d, r in rows}

    def resolve(table: dict[dt.date, Decimal]) -> dict[dt.date, Decimal]:
        out = {}
        for day in days:
            for back in range(FX_LOOKBACK_DAYS + 1):
                rate = table.get(day - dt.timedelta(days=back))
                if rate is not None:
                    out[day] = rate
                    break
        return out

    table = await load()
    resolved = resolve(table)
    if len(resolved) == len(days):
        return resolved

    fetched: dict[dt.date, Decimal] = {}
    cursor = first
    while cursor <= last:  # a API aceita até 10 anos por consulta
        chunk_end = min(cursor + dt.timedelta(days=365 * 5), last)
        fetched.update(await _bcb_range(client, cursor, chunk_end))
        cursor = chunk_end + dt.timedelta(days=1)
    if fetched:
        stmt = pg_insert(FxRate).values([{"day": d, "usd_brl": v} for d, v in fetched.items()])
        await session.execute(stmt.on_conflict_do_nothing(index_elements=["day"]))
        table.update(fetched)
    return resolve(table)


# ------------------------------------------------------------ cotação atual

_current_cache: dict[str, tuple[float, Decimal, Decimal]] = {}
CURRENT_TTL = 60.0


async def current_prices(client: httpx.AsyncClient, symbols: set[str]) -> dict[str, tuple[Decimal, Decimal]]:
    """{símbolo: (usd, brl)} — inclui "USD" (stablecoins) via USDT."""
    now = time.monotonic()
    wanted = {s for s in symbols if s in PRICE_SOURCES or s == STABLE}
    result = {s: (u, b) for s, (ts, u, b) in _current_cache.items() if s in wanted and now - ts < CURRENT_TTL}
    missing = wanted - result.keys()
    if not missing:
        return result
    ids = {("tether" if s == STABLE else PRICE_SOURCES[s][1]): s for s in missing}
    try:
        resp = await client.get(
            f"{COINGECKO_URL}/simple/price",
            params={"ids": ",".join(sorted(ids)), "vs_currencies": "usd,brl"},
            headers=_coingecko_headers(),
        )
        resp.raise_for_status()
        data = resp.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("CoinGecko simple/price falhou: %s", type(exc).__name__)
        return result
    for coin_id, symbol in ids.items():
        quote = data.get(coin_id) or {}
        if "usd" in quote and "brl" in quote:
            usd = Decimal("1") if symbol == STABLE else Decimal(str(quote["usd"]))
            brl = Decimal(str(quote["brl"]))
            _current_cache[symbol] = (now, usd, brl)
            result[symbol] = (usd, brl)
    return result


def clear_cache() -> None:
    _current_cache.clear()
