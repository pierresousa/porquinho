import datetime as dt
from decimal import Decimal

from app.core.db import SessionLocal
from app.modules.crypto.models import CryptoMovement, CryptoWallet
from app.modules.crypto.providers.bitcoin import parse_tx
from app.modules.crypto.service import _entry_cost
from app.modules.crypto.xpub import ExtendedKey, is_xpub

API = "/api/v1"
# Vetores oficiais (BIP44/49/84) da frase "abandon … about".
ZPUB = "zpub6rFR7y4Q2AijBEqTUquhVz398htDFrtymD9xYYfG1m4wAcvPhXNfE3EfH1r1ADqtfSdVCToUG868RvUUkgDKf31mGDtKsAYz2oz2AGutZYs"
YPUB = "ypub6Ww3ibxVfGzLrAH1PNcjyAWenMTbbAosGNB6VvmSEgytSER9azLDWCxoJwW7Ke7icmizBMXrzBx9979FfaHxHcrArf3zbeJJJUZPf663zsP"
XPUB = "xpub6BosfCnifzxcFwrSzQiqu2DBVTshkCXacvNsWGYJVVhhawA7d4R5WSWGFNbi8Aw6ZRc1brxMyWMzG3DSSSSoekkudhUd9yLb6qx39T9nMdj"


def test_xpub_derivation_matches_bip_vectors():
    assert ExtendedKey(ZPUB).address(0, 0) == "bc1qcr8te4kr609gcawutmrza0j4xv80jy8z306fyu"
    assert ExtendedKey(ZPUB).address(1, 0) == "bc1q8c6fshw2dlwun7ekn9qwf37cu2rn755upcp6el"
    assert ExtendedKey(YPUB).address(0, 0) == "37VucYSaXLCAsxYyAPfbSi9eh4iEcbShgf"
    assert ExtendedKey(XPUB).address(0, 0) == "1LqBGSKuX5yYUonjxT5qGfpUsXKYYWeabA"
    assert is_xpub(ZPUB) and not is_xpub(ZPUB[:-1] + "a") and not is_xpub("bc1qcr8te4kr609gcawutmrza0j4xv80jy8z306fyu")


def test_parse_tx_with_own_address_set():
    a, change, friend = "bc1qa", "bc1qchange", "bc1qfriend"
    tx = {
        "txid": "t1", "fee": 500, "status": {"confirmed": True, "block_time": 1_700_000_000},
        "vin": [{"prevout": {"scriptpubkey_address": a, "value": 100_000}}],
        "vout": [{"scriptpubkey_address": friend, "value": 30_000},
                 {"scriptpubkey_address": change, "value": 69_500}],
    }
    out, fee = parse_tx(tx, {a, change})
    assert (out.direction, out.quantity, out.counterparty) == ("out", Decimal("0.0003"), friend)
    assert (fee.direction, fee.quantity) == ("fee", Decimal("0.000005"))


async def test_add_xpub_and_set_entry_cost(client, auth):
    me = (await client.get(f"{API}/auth/me", headers=auth)).json()
    ws = me["workspaces"][0]["id"]
    async with SessionLocal() as session:
        wallet = CryptoWallet(workspace_id=ws, chain="bitcoin", address=ZPUB, created_at=dt.datetime.now(dt.UTC))
        session.add(wallet)
        await session.flush()
        entry = CryptoMovement(
            wallet_id=wallet.id, tx_hash="t1", position=0, occurred_at=dt.datetime(2026, 3, 1, tzinfo=dt.UTC),
            asset="BTC", price_symbol="BTC", direction="in", quantity=Decimal("0.01"),
            price_usd=Decimal("80000"), price_brl=Decimal("400000"),
        )
        session.add(entry)
        await session.commit()
        entry_id = entry.id

    [row] = (await client.get(f"{API}/crypto/entries", params={"asset": "BTC"}, headers=auth)).json()
    assert (row["day_cost_brl"], row["manual"]) == ("4000.00", False)
    # Comprou na corretora por R$ 3.500 (dias antes de sacar para a carteira).
    resp = await client.put(f"{API}/crypto/entries/{entry_id}/cost", json={"cost_brl": "3500.00"}, headers=auth)
    assert resp.status_code == 204, resp.text
    [row] = (await client.get(f"{API}/crypto/entries", params={"asset": "BTC"}, headers=auth)).json()
    assert (row["cost_brl"], row["cost_usd"], row["manual"]) == ("3500.00", "700.00", True)
    async with SessionLocal() as session:
        m = await session.get(CryptoMovement, entry_id)
        assert _entry_cost(m) == (Decimal("700.00"), Decimal("3500.00"))
    # Voltar para a cotação do dia.
    await client.put(f"{API}/crypto/entries/{entry_id}/cost", json={}, headers=auth)
    [row] = (await client.get(f"{API}/crypto/entries", params={"asset": "BTC"}, headers=auth)).json()
    assert row["manual"] is False
