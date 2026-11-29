import datetime as dt

from tests.test_planning_reports import _account, _month, _tx

API = "/api/v1"


async def test_month_review_lists_pending_items(client, auth):
    acc = await _account(client, auth)
    start = _month(0)
    second = start + dt.timedelta(days=1) if dt.date.today().day > 1 else start
    await _tx(client, auth, acc, start, "-87.40", "expense", "Xyz Mercadinho")
    await _tx(client, auth, acc, second, "-87.40", "expense", "Xyz Mercadinho")
    await _tx(client, auth, acc, start, "-15.00", "expense", "Qwerty Loja")

    data = (await client.get(f"{API}/insights/review", headers=auth)).json()
    assert data["month"] == start.strftime("%Y-%m")
    assert data["uncategorized_count"] >= 1
    [pair] = data["duplicates"]
    assert pair["a"]["amount"] == pair["b"]["amount"] == "-87.40"
    assert data["open_items"] >= 2

    # "Não é duplicata" some da lista.
    resp = await client.post(f"{API}/insights/review/not-duplicate", json={"key": pair["key"]}, headers=auth)
    assert resp.status_code == 204
    assert (await client.get(f"{API}/insights/review", headers=auth)).json()["duplicates"] == []
    bad = await client.post(f"{API}/insights/review/not-duplicate", json={"key": "outra"}, headers=auth)
    assert bad.status_code == 422
