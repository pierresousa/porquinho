"""Bitcoin via mempool.space (gratuito, sem chave)."""

import datetime as dt

import httpx

from app.modules.crypto.http import ProviderError
from app.modules.crypto.providers.types import FetchResult, RawMovement, units

BASE_URL = "https://mempool.space/api"
PAGE = 25
MAX_TXS = 2000


async def _get(client: httpx.AsyncClient, url: str):
    try:
        resp = await client.get(url)
    except httpx.HTTPError as exc:
        raise ProviderError("Não foi possível falar com o mempool.space. Tente de novo em instantes.") from exc
    if resp.status_code == 400:
        raise ProviderError("O mempool.space não reconheceu este endereço.")
    if resp.status_code >= 400:
        raise ProviderError(f"mempool.space respondeu {resp.status_code}.")
    return resp.json()


def parse_tx(tx: dict, address: str | set[str]) -> list[RawMovement]:
    """Movimentos da carteira numa transação. ``address`` pode ser o conjunto de endereços de uma xpub."""
    own = {address} if isinstance(address, str) else address
    status = tx.get("status") or {}
    if not status.get("confirmed"):
        return []
    when = dt.datetime.fromtimestamp(int(status["block_time"]), dt.UTC)
    txid = tx["txid"]
    received = sum(v.get("value", 0) for v in tx.get("vout", []) if v.get("scriptpubkey_address") in own)
    inputs = [v.get("prevout") or {} for v in tx.get("vin", [])]
    sent = sum(p.get("value", 0) for p in inputs if p.get("scriptpubkey_address") in own)

    def mv(position: int, direction: str, sats: int, counterparty: str | None) -> RawMovement:
        return RawMovement(txid, position, when, "BTC", None, "BTC", direction, units(sats, 8), counterparty)

    if sent == 0:
        sender = next((p.get("scriptpubkey_address") for p in inputs if p.get("scriptpubkey_address")), None)
        return [mv(0, "in", received, sender)] if received > 0 else []

    fee = int(tx.get("fee") or 0)
    net = sent - received - fee  # o que saiu para terceiros (troco descontado)
    recipient = next(
        (v.get("scriptpubkey_address") for v in tx.get("vout", [])
         if v.get("scriptpubkey_address") is not None and v.get("scriptpubkey_address") not in own),
        None,
    )
    result = []
    if net > 0:
        result.append(mv(0, "out", net, recipient))
    elif net < 0:
        result.append(mv(0, "in", -net, None))
    if fee > 0:
        result.append(mv(1, "fee", fee, None))
    return result


async def fetch(client: httpx.AsyncClient, address: str, cursor: str | None) -> FetchResult:
    txs: list[dict] = []
    last: str | None = None
    while len(txs) < MAX_TXS:
        url = f"{BASE_URL}/address/{address}/txs/chain" + (f"/{last}" if last else "")
        page = await _get(client, url)
        if not page:
            break
        reached_known = False
        for tx in page:
            if cursor and tx["txid"] == cursor:
                reached_known = True
                break
            txs.append(tx)
        if reached_known or len(page) < PAGE:
            break
        last = page[-1]["txid"]

    info = await _get(client, f"{BASE_URL}/address/{address}")
    stats = info.get("chain_stats") or {}
    balance = units(int(stats.get("funded_txo_sum", 0)) - int(stats.get("spent_txo_sum", 0)), 8)

    movements = [m for tx in txs for m in parse_tx(tx, address)]
    new_cursor = txs[0]["txid"] if txs else cursor  # a API lista do mais novo para o mais antigo
    return FetchResult(movements, new_cursor, balance, "mempool.space")


GAP_LIMIT = 20
MAX_INDEX = 500


async def _address_txs(client: httpx.AsyncClient, address: str, seen: dict[str, dict]) -> None:
    last: str | None = None
    while len(seen) < MAX_TXS:
        page = await _get(client, f"{BASE_URL}/address/{address}/txs/chain" + (f"/{last}" if last else ""))
        for tx in page or []:
            seen.setdefault(tx["txid"], tx)
        if not page or len(page) < PAGE:
            return
        last = page[-1]["txid"]


async def fetch_xpub(client: httpx.AsyncClient, xpub: str) -> FetchResult:
    """Percorre os endereços de recebimento (0/i) e de troco (1/i) até 20 seguidos sem uso.

    Sempre relê tudo: as transações repetidas são descartadas ao salvar.
    """
    from app.modules.crypto.xpub import ExtendedKey

    key = ExtendedKey(xpub)
    used: list[str] = []
    balance_sats = 0
    for change in (0, 1):
        gap = index = 0
        while gap < GAP_LIMIT and index < MAX_INDEX:
            address = key.address(change, index)
            stats = (await _get(client, f"{BASE_URL}/address/{address}")).get("chain_stats") or {}
            if int(stats.get("tx_count", 0)):
                used.append(address)
                balance_sats += int(stats.get("funded_txo_sum", 0)) - int(stats.get("spent_txo_sum", 0))
                gap = 0
            else:
                gap += 1
            index += 1

    seen: dict[str, dict] = {}
    for address in used:
        await _address_txs(client, address, seen)
    own = set(used)
    movements = [m for tx in seen.values() for m in parse_tx(tx, own)]
    return FetchResult(movements, None, units(balance_sats, 8), "mempool.space")
