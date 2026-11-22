"""Redes EVM via APIs compatíveis com o Etherscan (Etherscan V2, Routescan)."""

import asyncio
import datetime as dt
from collections import Counter

import httpx

from app.modules.crypto.chains import Chain, Source, evm_sources
from app.modules.crypto.http import ProviderError
from app.modules.crypto.providers.types import FetchResult, RawMovement, units

PAGE_SIZE = 1000
MAX_PAGES = 10
THROTTLE_SECONDS = 0.4  # o plano grátis do Etherscan aceita ~3 chamadas/s


async def _call(client: httpx.AsyncClient, source: Source, params: dict) -> list | str:
    if THROTTLE_SECONDS:
        await asyncio.sleep(THROTTLE_SECONDS)
    try:
        resp = await client.get(source.base_url, params={**params, **source.params})
    except httpx.HTTPError as exc:
        raise ProviderError(f"Não foi possível falar com {source.name}.") from exc
    if resp.status_code >= 400:
        raise ProviderError(f"{source.name} respondeu {resp.status_code}.")
    body = resp.json()
    result = body.get("result")
    if str(body.get("status")) == "0":
        text = f"{body.get('message', '')} {result if isinstance(result, str) else ''}".lower()
        if isinstance(result, list) or "no transactions" in text or "no records" in text:
            return []
        raise ProviderError(f"{source.name}: {result or body.get('message')}")
    return result


async def _pages(client: httpx.AsyncClient, source: Source, action: str, address: str, start_block: int) -> list[dict]:
    rows: list[dict] = []
    for page in range(1, MAX_PAGES + 1):
        chunk = await _call(
            client,
            source,
            {
                "module": "account",
                "action": action,
                "address": address,
                "startblock": start_block,
                "endblock": 99999999,
                "page": page,
                "offset": PAGE_SIZE,
                "sort": "asc",
            },
        )
        rows.extend(chunk or [])
        if len(chunk or []) < PAGE_SIZE:
            break
    return rows


def parse(chain: Chain, address: str, normal: list[dict], internal: list[dict], tokens: list[dict]) -> list[RawMovement]:
    def when(row: dict) -> dt.datetime:
        return dt.datetime.fromtimestamp(int(row["timeStamp"]), dt.UTC)

    native = chain.native_symbol
    native_price = chain.native_price_symbol
    out: list[RawMovement] = []

    for row in normal:
        sender, receiver = row.get("from", "").lower(), (row.get("to") or "").lower()
        value = int(row.get("value") or 0)
        ok = str(row.get("isError", "0")) != "1"
        if ok and value > 0 and sender != receiver:
            if receiver == address:
                out.append(RawMovement(row["hash"], 0, when(row), native, None, native_price, "in", units(value, 18), sender))
            elif sender == address:
                out.append(RawMovement(row["hash"], 0, when(row), native, None, native_price, "out", units(value, 18), receiver))
        if sender == address:
            fee = int(row.get("gasUsed") or 0) * int(row.get("gasPrice") or 0)
            if fee > 0:
                out.append(RawMovement(row["hash"], 1, when(row), native, None, native_price, "fee", units(fee, 18), None))

    seen: Counter[str] = Counter()
    for row in internal:
        if str(row.get("isError", "0")) == "1":
            continue
        value = int(row.get("value") or 0)
        sender, receiver = row.get("from", "").lower(), (row.get("to") or "").lower()
        if value <= 0 or sender == receiver:
            continue
        position = 100 + seen[row["hash"]]
        seen[row["hash"]] += 1
        if receiver == address:
            out.append(RawMovement(row["hash"], position, when(row), native, None, native_price, "in", units(value, 18), sender))
        elif sender == address:
            out.append(RawMovement(row["hash"], position, when(row), native, None, native_price, "out", units(value, 18), receiver))

    seen = Counter()
    for row in tokens:
        contract = (row.get("contractAddress") or "").lower()
        known = chain.tokens.get(contract)
        try:
            decimals = known.decimals if known else int(row.get("tokenDecimal") or 0)
        except ValueError:
            continue
        symbol = known.symbol if known else (row.get("tokenSymbol") or "?")[:30]
        sender, receiver = row.get("from", "").lower(), (row.get("to") or "").lower()
        value = int(row.get("value") or 0)
        position = 1000 + seen[row["hash"]]
        seen[row["hash"]] += 1
        if value <= 0 or sender == receiver:
            continue
        price_symbol = known.price_symbol if known else None
        if receiver == address:
            out.append(RawMovement(row["hash"], position, when(row), symbol, contract, price_symbol, "in", units(value, decimals), sender))
        elif sender == address:
            out.append(RawMovement(row["hash"], position, when(row), symbol, contract, price_symbol, "out", units(value, decimals), receiver))
    return out


async def has_activity(client: httpx.AsyncClient, chain: Chain, address: str) -> bool:
    """Consulta rápida: o endereço tem alguma transação, token ou saldo nesta rede?"""
    last_error: ProviderError | None = None
    for source in evm_sources(chain):
        try:
            for action in ("txlist", "tokentx"):
                rows = await _call(client, source, {"module": "account", "action": action, "address": address,
                                                    "page": 1, "offset": 1, "sort": "asc"})
                if rows:
                    return True
            balance = await _call(client, source, {"module": "account", "action": "balance", "address": address,
                                                   "tag": "latest"})
            return str(balance).isdigit() and int(balance) > 0
        except ProviderError as exc:
            last_error = exc
    if last_error:
        raise last_error
    return False


async def fetch(client: httpx.AsyncClient, chain: Chain, address: str, cursor: str | None) -> FetchResult:
    sources = evm_sources(chain)
    if not sources:
        raise ProviderError(f"{chain.name} está indisponível: falta configurar a chave do Etherscan no servidor.")
    start = int(cursor) if cursor and cursor.isdigit() else 0
    last_error: ProviderError | None = None
    for source in sources:
        try:
            normal = await _pages(client, source, "txlist", address, start)
            internal = await _pages(client, source, "txlistinternal", address, start)
            tokens = await _pages(client, source, "tokentx", address, start)
            balance_raw = await _call(client, source, {"module": "account", "action": "balance", "address": address, "tag": "latest"})
        except ProviderError as exc:
            last_error = exc
            continue
        blocks = [int(r["blockNumber"]) for r in (*normal, *internal, *tokens) if r.get("blockNumber")]
        new_cursor = str(max(blocks)) if blocks else cursor
        balance = units(balance_raw, 18) if isinstance(balance_raw, (str, int)) and str(balance_raw).isdigit() else None
        return FetchResult(parse(chain, address, normal, internal, tokens), new_cursor, balance, source.name)
    if chain.key == "bsc":
        raise ProviderError(
            "BNB Chain não tem fonte gratuita disponível agora (o Etherscan cobra por essa rede). "
            f"Detalhe: {last_error}"
        )
    raise last_error or ProviderError("Nenhuma fonte disponível.")
