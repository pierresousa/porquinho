import datetime as dt

from tests.test_planning_reports import _account, _cats, _tx

API = "/api/v1"


async def test_split_transaction_into_categories(client, auth):
    acc = await _account(client, auth)
    cats = await _cats(client, auth)
    day = dt.date.today().replace(day=1)
    await _tx(client, auth, acc, day, "-150.00", "expense", "Supermercado Bom Preço", category_id=cats["Mercado"])
    items = (await client.get(f"{API}/transactions", headers=auth)).json()["items"]
    tx_id = items[0]["id"]
    pharmacy = next(v for k, v in cats.items() if k.startswith("Farm") or k == "Saúde")

    bad = await client.put(f"{API}/transactions/{tx_id}/split",
                           json={"parts": [{"category_id": cats["Mercado"], "amount": "100.00"},
                                           {"category_id": pharmacy, "amount": "40.00"}]}, headers=auth)
    assert bad.status_code == 422 and "150,00" in bad.json()["detail"]

    resp = await client.put(f"{API}/transactions/{tx_id}/split",
                            json={"parts": [{"category_id": cats["Mercado"], "amount": "110.00"},
                                            {"category_id": pharmacy, "amount": "40.00"}]}, headers=auth)
    assert resp.status_code == 200, resp.text
    split = resp.json()
    assert split["total"] == "150.00" and [p["amount"] for p in split["parts"]] == ["110.00", "40.00"]

    page = (await client.get(f"{API}/transactions", headers=auth)).json()
    assert page["total"] == 2 and page["totals"]["expense"] == "150.00"
    child = next(t for t in page["items"] if t["split_parent_id"] == tx_id)
    assert child["amount"] == "-40.00" and child["category"]["id"] == pharmacy

    # Pela parte também se chega à divisão inteira; uma parte só desfaz.
    assert (await client.get(f"{API}/transactions/{child['id']}/split", headers=auth)).json()["parent_id"] == tx_id
    undo = await client.put(f"{API}/transactions/{child['id']}/split",
                            json={"parts": [{"category_id": cats["Mercado"], "amount": "150.00"}]}, headers=auth)
    assert undo.status_code == 200 and len(undo.json()["parts"]) == 1
    page = (await client.get(f"{API}/transactions", headers=auth)).json()
    assert page["total"] == 1 and page["items"][0]["amount"] == "-150.00"

    # Apagar uma parte devolve o valor ao original.
    await client.put(f"{API}/transactions/{tx_id}/split",
                     json={"parts": [{"amount": "100.00"}, {"amount": "50.00"}]}, headers=auth)
    child = next(t for t in (await client.get(f"{API}/transactions", headers=auth)).json()["items"]
                 if t["split_parent_id"])
    assert (await client.delete(f"{API}/transactions/{child['id']}", headers=auth)).status_code == 204
    [only] = (await client.get(f"{API}/transactions", headers=auth)).json()["items"]
    assert only["amount"] == "-150.00"


async def test_tags_filter_and_summary(client, auth):
    acc = await _account(client, auth)
    day = dt.date.today().replace(day=1)
    await _tx(client, auth, acc, day, "-300.00", "expense", "Pousada", tags=["Viagem Praia", " viagem praia "])
    await _tx(client, auth, acc, day, "-80.00", "expense", "Restaurante", tags=["Viagem Praia"])
    await _tx(client, auth, acc, day, "-20.00", "expense", "Padaria")
    items = (await client.get(f"{API}/transactions", headers=auth)).json()["items"]
    padaria = next(t for t in items if t["description"] == "Padaria")
    resp = await client.patch(f"{API}/transactions/{padaria['id']}", json={"tags": ["Casa"]}, headers=auth)
    assert resp.status_code == 200 and resp.json()["tags"] == ["Casa"]

    page = (await client.get(f"{API}/transactions", params={"tag": "Viagem Praia"}, headers=auth)).json()
    assert page["total"] == 2 and page["totals"]["expense"] == "380.00"
    summary = {t["tag"]: t for t in (await client.get(f"{API}/transactions/tags", headers=auth)).json()}
    assert (summary["Viagem Praia"]["count"], summary["Viagem Praia"]["expense"]) == (2, "380.00")
    assert summary["Casa"]["expense"] == "20.00"
