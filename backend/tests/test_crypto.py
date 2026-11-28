"""Cripto com APIs externas simuladas (nenhuma chamada real à internet)."""

import datetime as dt
from decimal import Decimal

import httpx
import pytest
from sqlalchemy import update

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.modules.crypto import http as crypto_http
from app.modules.crypto import pricing
from app.modules.crypto.models import CryptoWallet
from app.modules.crypto.providers import evm

API = "/api/v1"
D = Decimal

BTC = "bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh"
W1 = "0x1111111111111111111111111111111111111111"
W2 = "0x2222222222222222222222222222222222222222"
USDC = "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"
DAY1 = dt.datetime(2026, 3, 2, 12, tzinfo=dt.UTC)
DAY2 = dt.datetime(2026, 3, 10, 12, tzinfo=dt.UTC)


def ts(moment: dt.datetime) -> int:
    return int(moment.timestamp())


BTC_TXS = [
    {  # mais novo primeiro (como a API devolve)
        "txid": "t2",
        "status": {"confirmed": True, "block_time": ts(DAY2)},
        "fee": 10000,
        "vin": [{"prevout": {"scriptpubkey_address": BTC, "value": 1_000_000}}],
        "vout": [
            {"scriptpubkey_address": "bc1destino", "value": 400_000},
            {"scriptpubkey_address": BTC, "value": 590_000},  # troco
        ],
    },
    {
        "txid": "t1",
        "status": {"confirmed": True, "block_time": ts(DAY1)},
        "fee": 500,
        "vin": [{"prevout": {"scriptpubkey_address": "bc1origem", "value": 2_000_000}}],
        "vout": [
            {"scriptpubkey_address": BTC, "value": 1_000_000},
            {"scriptpubkey_address": "bc1origem", "value": 999_500},
        ],
    },
]


def _tx(h, block, moment, sender, to, value, gas_price=0, gas_used=21000, error="0"):
    return {"hash": h, "blockNumber": str(block), "timeStamp": str(ts(moment)), "from": sender, "to": to,
            "value": str(value), "isError": error, "gasUsed": str(gas_used), "gasPrice": str(gas_price)}


EVM_DATA = {
    W1: {
        "txlist": [
            _tx("h1", 100, DAY1, "0xexterno", W1, 10**18, gas_price=10**9),
            _tx("h2", 200, DAY2, W1, W2, 5 * 10**17, gas_price=2 * 10**10),
            _tx("h3", 210, DAY2, W1, "0xcontrato", 0, gas_price=10**10, gas_used=50000, error="1"),
        ],
        "txlistinternal": [_tx("h4", 220, DAY2, "0xcontrato", W1, 10**17)],
        "tokentx": [
            {**_tx("h5", 150, DAY1, "0xexterno", W1, 100_000_000), "contractAddress": USDC,
             "tokenSymbol": "USDC", "tokenDecimal": "6"},
            {**_tx("h6", 160, DAY1, "0xgolpe", W1, 10**20), "contractAddress": "0xspam",
             "tokenSymbol": "FREEAIRDROP", "tokenDecimal": "18"},
        ],
        "balance": "599080000000000000",
    },
    W2: {
        "txlist": [_tx("h2", 200, DAY2, W1, W2, 5 * 10**17, gas_price=2 * 10**10)],
        "txlistinternal": [],
        "tokentx": [],
        "balance": str(5 * 10**17),
    },
}


def _days(start: dt.date, end: dt.date):
    while start <= end:
        yield start
        start += dt.timedelta(days=1)


def handler(request: httpx.Request) -> httpx.Response:
    url, params = request.url, dict(request.url.params)
    if url.host == "mempool.space":
        if url.path.endswith(f"/address/{BTC}/txs/chain"):
            return httpx.Response(200, json=BTC_TXS)
        if url.path.endswith(f"/address/{BTC}"):
            return httpx.Response(200, json={"chain_stats": {"funded_txo_sum": 1_590_000, "spent_txo_sum": 1_000_000}})
        return httpx.Response(200, json=[])
    if url.host == "api.etherscan.io":
        data = EVM_DATA.get(params["address"], {}) if params.get("chainid", "1") == "1" else {}
        if params["action"] == "balance":
            return httpx.Response(200, json={"status": "1", "message": "OK", "result": data.get("balance", "0")})
        rows = data.get(params["action"], [])
        if not rows:
            return httpx.Response(200, json={"status": "0", "message": "No transactions found", "result": []})
        return httpx.Response(200, json={"status": "1", "message": "OK", "result": rows})
    if url.host == "api.exchange.coinbase.com":
        close = {"BTC-USD": 50000, "ETH-USD": 2000}[url.path.split("/")[2]]
        start = dt.date.fromisoformat(params["start"][:10])
        end = dt.date.fromisoformat(params["end"][:10]) - dt.timedelta(days=1)
        rows = [[ts(dt.datetime.combine(d, dt.time(), dt.UTC)), close, close, close, close, 1] for d in _days(start, end)]
        return httpx.Response(200, json=list(reversed(rows)))
    if url.host == "api.bcb.gov.br":
        start = dt.datetime.strptime(params["dataInicial"], "%d/%m/%Y").date()
        end = dt.datetime.strptime(params["dataFinal"], "%d/%m/%Y").date()
        return httpx.Response(200, json=[{"data": d.strftime("%d/%m/%Y"), "valor": "5.00"} for d in _days(start, end)])
    if url.host == "api.coingecko.com" and url.path.endswith("/simple/price"):
        return httpx.Response(200, json={
            "bitcoin": {"usd": 60000, "brl": 300000},
            "ethereum": {"usd": 3000, "brl": 15000},
            "tether": {"usd": 1, "brl": 5},
        })
    return httpx.Response(404, json={})


@pytest.fixture(autouse=True)
def fake_internet(monkeypatch):
    monkeypatch.setattr(crypto_http, "client_factory", lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(evm, "THROTTLE_SECONDS", 0)
    monkeypatch.setattr(pricing, "THROTTLE_SECONDS", 0)
    pricing.clear_cache()
    yield
    pricing.clear_cache()


async def _add(client, auth, chain, address, label=None):
    resp = await client.post(f"{API}/crypto/wallets", json={"chain": chain, "address": address, "label": label},
                             headers=auth)
    assert resp.status_code == 201, resp.text
    return resp.json()


async def test_bitcoin_average_cost(client, auth):
    result = await _add(client, auth, "bitcoin", BTC, "Cold wallet")
    assert result == {"ok": True, "new_movements": 3, "error": None}

    data = (await client.get(f"{API}/crypto/portfolio", headers=auth)).json()
    btc = data["assets"][0]
    assert btc["asset"] == "BTC"
    assert D(btc["quantity"]) == D("0.0059")
    assert btc["average_cost_usd"] == "50000.00"
    assert btc["average_cost_brl"] == "250000.00"  # 50.000 × PTAX 5,00
    assert btc["cost_basis_brl"] == "1475.00"
    assert btc["value_brl"] == "1770.00"
    assert btc["pnl_brl"] == "295.00"
    assert btc["value_usd"] == "354.00" and btc["cost_basis_usd"] == "295.00" and btc["pnl_usd"] == "59.00"
    assert data["value_usd"] == "354.00"
    wallet = data["wallets"][0]
    assert wallet["native_mismatch"] is False and wallet["label"] == "Cold wallet"

    # Sincronizar de novo não duplica nada.
    again = (await client.post(f"{API}/crypto/wallets/{wallet['id']}/sync", headers=auth)).json()
    assert again["new_movements"] == 0


async def test_evm_with_internal_transfer_fees_and_tokens(client, auth, monkeypatch):
    monkeypatch.setattr(get_settings(), "etherscan_api_key", "chave-de-teste")
    await _add(client, auth, "ethereum", W1.upper().replace("0X", "0x"))  # normaliza para minúsculas
    await _add(client, auth, "ethereum", W2)

    data = (await client.get(f"{API}/crypto/portfolio", headers=auth)).json()
    assets = {a["asset"]: a for a in data["assets"]}
    eth = assets["ETH"]
    # 1 − 0,5 (para W2) − taxas 0,00042 e 0,0005 + 0,1 (interna) em W1, + 0,5 em W2
    assert D(eth["quantity"]) == D("1.09908")
    # A transferência W1 → W2 é interna: não muda o preço médio.
    assert eth["average_cost_brl"] == "10000.00"
    assert eth["cost_complete"] is True
    usdc = assets["USDC"]
    assert D(usdc["quantity"]) == D("100") and usdc["average_cost_brl"] == "5.00"
    assert data["other_tokens"] == 1  # o "airdrop" sem cotação fica fora dos totais

    w1 = next(w for w in data["wallets"] if w["address"] == W1)
    balances = {b["asset"]: D(b["quantity"]) for b in w1["balances"]}
    assert balances["ETH"] == D("0.59908")
    assert w1["native_mismatch"] is False

    dup = await client.post(f"{API}/crypto/wallets", json={"chain": "ethereum", "address": W2}, headers=auth)
    assert dup.status_code == 409


async def test_chain_availability_and_validation(client, auth, monkeypatch):
    monkeypatch.setattr(get_settings(), "etherscan_api_key", None)
    chains = {c["key"]: c for c in (await client.get(f"{API}/crypto/chains", headers=auth)).json()}
    assert chains["bitcoin"]["available"] and chains["base"]["available"]
    assert chains["ethereum"]["available"] is False

    result = await _add(client, auth, "ethereum", W1)
    assert result["ok"] is False and "Etherscan" in result["error"]

    bad = await client.post(f"{API}/crypto/wallets", json={"chain": "bitcoin", "address": "nao-e-endereco"},
                            headers=auth)
    assert bad.status_code == 422
    unknown = await client.post(f"{API}/crypto/wallets", json={"chain": "solana", "address": W1}, headers=auth)
    assert unknown.status_code == 422


async def test_wallets_are_private_per_workspace(client, auth):
    wallet_id = (await client.get(f"{API}/crypto/portfolio", headers=auth)).json()["wallets"]
    assert wallet_id == []
    await _add(client, auth, "bitcoin", BTC)
    group = (await client.post(f"{API}/workspaces", json={"name": "Família"}, headers=auth)).json()["id"]
    other = (await client.get(f"{API}/crypto/portfolio", headers={**auth, "X-Workspace-Id": group})).json()
    assert other["wallets"] == [] and other["assets"] == []


async def test_sync_stale_only_refreshes_old_wallets(client, auth):
    await _add(client, auth, "bitcoin", BTC)
    # Acabou de sincronizar: abrir a aba não chama a rede de novo.
    assert (await client.post(f"{API}/crypto/sync-stale", headers=auth)).json() == {"synced": 0}

    async with SessionLocal() as session:
        await session.execute(
            update(CryptoWallet).values(last_synced_at=dt.datetime.now(dt.UTC) - dt.timedelta(hours=2))
        )
        await session.commit()
    assert (await client.post(f"{API}/crypto/sync-stale", headers=auth)).json() == {"synced": 1}


W3 = "0x3333333333333333333333333333333333333333"[:-1] + "9"  # carteira do teste de golpes
FRIEND = "0x5555555555555555555555555555555555555555"
POISON = "0x5555" + "ab" * 16 + "5555"
FAKE_USDT = "0x" + "fa" * 20
EVM_DATA[W3] = {
    "txlist": [
        _tx("g1", 300, DAY1, "0xexterno", W3, 10**18),
        _tx("g2", 310, DAY2, W3, FRIEND, 2 * 10**17),
        _tx("g3", 320, DAY2, POISON, W3, 10**13),  # "poeira" de um endereço parecido
    ],
    "txlistinternal": [],
    "tokentx": [
        {**_tx("g4", 330, DAY2, POISON, W3, 5 * 10**6), "contractAddress": FAKE_USDT, "tokenSymbol": "USDT",
         "tokenDecimal": "6"},
    ],
    "balance": str(8 * 10**17 + 10**13),
}


async def test_address_discovery_scam_warnings_and_period(client, auth, monkeypatch):
    monkeypatch.setattr(get_settings(), "etherscan_api_key", "chave-de-teste")
    resp = await client.post(f"{API}/crypto/addresses", json={"address": W3, "label": "Principal"}, headers=auth)
    assert resp.status_code == 201, resp.text
    result = resp.json()
    status = {c["chain"]: c["status"] for c in result["checks"]}
    assert result["added"] == ["ethereum"] and status["ethereum"] == "found"
    assert status["arbitrum"] == "empty"
    assert status["base"] in ("empty", "error")  # Routescan fora do ar no teste: não trava o resto
    assert result["new_movements"] > 0

    again = (await client.post(f"{API}/crypto/addresses", json={"address": W3}, headers=auth)).json()
    assert again["added"] == [] and {c["chain"]: c["status"] for c in again["checks"]}["ethereum"] == "already"

    btc = (await client.post(f"{API}/crypto/addresses", json={"address": BTC}, headers=auth)).json()
    assert btc["added"] == ["bitcoin"]
    bad = await client.post(f"{API}/crypto/addresses", json={"address": "nao-e-um-endereco"}, headers=auth)
    assert bad.status_code == 422

    data = (await client.get(f"{API}/crypto/portfolio",
                             params={"date_from": DAY1.date().isoformat(), "date_to": DAY1.date().isoformat()},
                             headers=auth)).json()
    kinds = {w["kind"] for w in data["warnings"]}
    assert kinds == {"lookalike_address", "fake_token"}
    poison = next(w for w in data["warnings"] if w["kind"] == "lookalike_address")
    assert poison["counterparty"] == POISON and poison["resembles"] == FRIEND
    eth = next(a for a in data["assets"] if a["asset"] == "ETH")
    assert eth["average_cost_brl"] == "10000.00"  # a poeira do golpista não entra no preço médio
    period = {a["asset"]: a for a in data["period"]["assets"]}
    assert period["ETH"]["buys"] == 1 and D(period["ETH"]["bought_quantity"]) == 1
    assert period["ETH"]["average_brl"] == "10000.00" and period["BTC"]["buys"] == 1

    # Períodos salvos: aparecem sempre no portfólio, sem precisar escolher datas.
    day1 = DAY1.date().isoformat()
    saved = await client.post(f"{API}/crypto/periods", json={"name": "Acumulação", "date_from": day1, "date_to": day1},
                              headers=auth)
    assert saved.status_code == 201, saved.text
    ongoing = await client.post(f"{API}/crypto/periods", json={"name": "Agora", "date_from": "2026-03-05"}, headers=auth)
    assert ongoing.status_code == 201
    bad = await client.post(f"{API}/crypto/periods", json={"name": "x", "date_from": "2026-03-05", "date_to": "2026-03-01"},
                            headers=auth)
    assert bad.status_code == 422
    data = (await client.get(f"{API}/crypto/portfolio", headers=auth)).json()
    periods = {p["name"]: p for p in data["saved_periods"]}
    assert periods["Acumulação"]["ongoing"] is False and periods["Agora"]["ongoing"] is True
    acc = {a["asset"]: a for a in periods["Acumulação"]["assets"]}
    assert acc["ETH"]["average_brl"] == "10000.00"
    assert await client.put(f"{API}/crypto/periods/{periods['Agora']['id']}",
                            json={"name": "Agora (2026)", "date_from": "2026-03-05"}, headers=auth)
    assert (await client.delete(f"{API}/crypto/periods/{periods['Acumulação']['id']}", headers=auth)).status_code == 204
    names = [p["name"] for p in (await client.get(f"{API}/crypto/portfolio", headers=auth)).json()["saved_periods"]]
    assert names == ["Agora (2026)"]


def test_wbtc_on_l2s_is_recognized_not_flagged():
    from app.modules.crypto.chains import CHAINS, IMITATED_SYMBOLS
    from app.modules.crypto.providers.evm import parse

    me = "0x" + "ab" * 20
    for chain, contract in (
        ("arbitrum", "0x2f2a2543B76A4166549F7aaB2e75Bef0aefC5B0f"),
        ("polygon", "0x1BFD67037B42Cf73acF2047067bd4F2C47D9BfD6"),
    ):
        row = {**_tx("w1", 1, DAY1, "0x" + "cd" * 20, me, 589392), "contractAddress": contract,
               "tokenSymbol": "WBTC", "tokenDecimal": "8"}
        [mv] = parse(CHAINS[chain], me, [], [], [row])
        assert (mv.asset, mv.price_symbol, mv.quantity) == ("WBTC", "BTC", Decimal("0.00589392"))
        assert "WBTC" in IMITATED_SYMBOLS  # só contratos desconhecidos com esse nome viram alerta


async def test_current_price_falls_back_when_coingecko_is_rate_limited():
    def limited(request: httpx.Request) -> httpx.Response:
        url = request.url
        if url.host == "api.coingecko.com":
            return httpx.Response(429, json={"status": {"error_code": 429}})
        if url.host == "api.exchange.coinbase.com" and url.path == "/products/BTC-USD/ticker":
            return httpx.Response(200, json={"price": "90000.50"})
        if url.host == "api.coinbase.com" and url.path == "/v2/exchange-rates":
            return httpx.Response(200, json={"data": {"currency": "USD", "rates": {"BRL": "5.40"}}})
        return httpx.Response(404, json={})

    pricing.clear_cache()
    async with httpx.AsyncClient(transport=httpx.MockTransport(limited)) as client:
        quotes = await pricing.current_prices(client, {"BTC", "USD"})
    assert quotes["BTC"] == (Decimal("90000.50"), Decimal("90000.50") * Decimal("5.40"))
    assert quotes["USD"] == (Decimal("1"), Decimal("5.40"))

    # Tudo fora do ar: vale a última cotação boa (até 6 h).
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(503))) as client:
        pricing._current_cache["BTC"] = (pricing.time.monotonic() - 120, Decimal("1"), Decimal("5"))
        assert (await pricing.current_prices(client, {"BTC"}))["BTC"] == (Decimal("1"), Decimal("5"))
    pricing.clear_cache()
