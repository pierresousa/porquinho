"""Cotações da B3 (atraso de ~15 min). Fonte principal: Yahoo Finance (sem chave);
reserva: brapi.dev (com BRAPI_TOKEN). Guardamos em cache por 15 minutos."""

import asyncio
import datetime as dt
import logging
from decimal import Decimal

import httpx
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.crypto.http import new_client
from app.modules.stocks.models import StockQuote

logger = logging.getLogger(__name__)
TTL = dt.timedelta(minutes=15)


async def _yahoo(client: httpx.AsyncClient, ticker: str) -> tuple[Decimal, Decimal | None, str | None] | None:
    try:
        resp = await client.get(
            f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}.SA", params={"range": "5d", "interval": "1d"}
        )
        if resp.status_code != 200:
            return None
        meta = resp.json()["chart"]["result"][0]["meta"]
        price = meta.get("regularMarketPrice")
        if price is None:
            return None
        prev = meta.get("chartPreviousClose") or meta.get("previousClose")
        name = meta.get("longName") or meta.get("shortName")
        return Decimal(str(price)), Decimal(str(prev)) if prev else None, name
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError):
        return None


async def _brapi(client: httpx.AsyncClient, ticker: str) -> tuple[Decimal, Decimal | None, str | None] | None:
    token = get_settings().brapi_token
    if not token:
        return None
    try:
        resp = await client.get(f"https://brapi.dev/api/quote/{ticker}", params={"token": token})
        if resp.status_code != 200:
            return None
        r = resp.json()["results"][0]
        price = r.get("regularMarketPrice")
        if price is None:
            return None
        prev = r.get("regularMarketPreviousClose")
        return Decimal(str(price)), Decimal(str(prev)) if prev else None, r.get("longName") or r.get("shortName")
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError):
        return None


async def get_quotes(session: AsyncSession, tickers: set[str], force: bool = False) -> dict[str, StockQuote]:
    if not tickers:
        return {}
    cached = {
        q.ticker: q for q in await session.scalars(select(StockQuote).where(StockQuote.ticker.in_(tickers)))
    }
    now = dt.datetime.now(dt.UTC)
    stale = [t for t in tickers if force or t not in cached or now - cached[t].fetched_at > TTL]
    if stale:
        async with new_client() as client:
            async def one(ticker: str):
                found = await _yahoo(client, ticker)
                if found is not None:
                    return ticker, found, "Yahoo Finance"
                return ticker, await _brapi(client, ticker), "brapi.dev"

            results = await asyncio.gather(*(one(t) for t in stale))
        for ticker, found, source in results:
            if found is None:
                continue
            price, prev, name = found
            values = {"ticker": ticker, "name": (name or "")[:120] or None, "price": price, "previous_close": prev,
                      "source": source, "fetched_at": now}
            await session.execute(
                pg_insert(StockQuote).values(**values).on_conflict_do_update(index_elements=["ticker"], set_=values)
            )
        await session.flush()
        cached = {
            q.ticker: q
            for q in await session.scalars(
                select(StockQuote).where(StockQuote.ticker.in_(tickers)).execution_options(populate_existing=True)
            )
        }
    return cached
