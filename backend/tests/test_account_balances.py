from decimal import Decimal as D

from tests.test_imports_api import _account, _commit_payload, _preview
from tests.test_parsers import OFX_CHECKING

API = "/api/v1"


def _ofx(balance: str) -> bytes:
    return OFX_CHECKING.replace(
        "</BANKTRANLIST>", f"</BANKTRANLIST><LEDGERBAL><BALAMT>{balance}<DTASOF>20261031</LEDGERBAL>"
    ).encode()


async def test_balance_snapshots_estimate_and_gaps(client, auth):
    acc = await _account(client, auth, institution="itau")
    # Saldo informado: R$ 2.000 no fim de 01/10.
    resp = await client.post(f"{API}/accounts/{acc}/balances", json={"date": "2026-10-01", "amount": "2000.00"},
                             headers=auth)
    assert resp.status_code == 201, resp.text
    assert resp.json()["estimate"] == "2000.00"

    # Extrato de outubro: −45 e +5.000; o banco diz que fechou com 6.900 (deveria ser 6.955).
    preview = (await _preview(client, auth, acc, _ofx("6900.00"))).json()
    assert (preview["balance_date"], preview["balance_amount"]) == ("2026-10-31", "6900.00")
    commit = await client.post(f"{API}/imports/commit", json={**_commit_payload(preview),
                                                               "balance_date": preview["balance_date"],
                                                               "balance_amount": preview["balance_amount"]},
                               headers=auth)
    assert commit.status_code == 201, commit.text
    [view] = (await client.get(f"{API}/accounts/balances", headers=auth)).json()
    assert view["estimate"] == "6900.00" and view["as_of"] == "2026-10-31"
    [gap] = view["gaps"]
    assert (gap["expected"], gap["reported"], gap["diff"]) == ("6955.00", "6900.00", "-55.00")
    assert "abaixo" in gap["text"]
    assert {s["source"] for s in view["snapshots"]} == {"manual", "statement"}

    # Desfazer a importação apaga a foto que veio do extrato (e os lançamentos).
    assert (await client.delete(f"{API}/imports/{commit.json()['batch_id']}", headers=auth)).status_code == 200
    [view] = (await client.get(f"{API}/accounts/balances", headers=auth)).json()
    assert [s["source"] for s in view["snapshots"]] == ["manual"] and view["gaps"] == []

    # Cartão não tem saldo.
    card = await _account(client, auth, "credit_card")
    bad = await client.post(f"{API}/accounts/{card}/balances", json={"date": "2026-10-01", "amount": "1"}, headers=auth)
    assert bad.status_code == 422

    # Entra no patrimônio como "Dinheiro em conta".
    wealth = (await client.get(f"{API}/wealth", headers=auth)).json()
    cash = next(p for p in wealth["parts"] if p["key"] == "cash")
    assert D(cash["value"]) == D("2000.00")
