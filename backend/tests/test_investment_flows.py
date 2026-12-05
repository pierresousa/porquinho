"""Aplicações e resgates por mês e conversão de lançamentos antigos para Investimento."""

import datetime as dt

API = "/api/v1"


async def _setup(client, auth):
    acc = (await client.post(f"{API}/accounts", json={"name": "Conta", "type": "checking"}, headers=auth)).json()["id"]
    today = dt.date.today().isoformat()

    async def add(description, amount, kind, **extra):
        resp = await client.post(f"{API}/transactions", headers=auth, json={
            "account_id": acc, "date": today, "description": description, "amount": amount, "kind": kind, **extra})
        assert resp.status_code == 201, resp.text
        return resp.json()

    return acc, add


async def test_convert_old_movements_and_monthly_flows(client, auth):
    acc, add = await _setup(client, auth)
    old_transfer = await add("APLICACAO RDB", "-1000.00", "transfer")
    old_expense = await add("Dinheiro guardado", "-200.00", "expense")
    old_income = await add("Resgate CDB", "300.00", "income")
    await add("Mercado", "-50.00", "expense")
    await add("Troca de fundo", "-100.00", "investment", investment_action="rebalance")
    # Depósito numa caixinha do Porquinho não é investimento.
    env = await client.post(f"{API}/envelopes", json={"name": "Casa", "category_ids": []}, headers=auth)
    eid = env.json()["envelopes"][0]["id"]
    await client.post(f"{API}/envelopes/{eid}/deposit", json={"amount": "80.00"}, headers=auth)

    found = (await client.get(f"{API}/investments/flows/candidates", headers=auth)).json()
    assert {c["id"] for c in found} == {old_transfer["id"], old_expense["id"], old_income["id"]}
    actions = {c["description"]: c["action"] for c in found}
    assert actions == {"APLICACAO RDB": "application", "Dinheiro guardado": "application", "Resgate CDB": "redemption"}

    today = dt.date.today()
    dash_url = f"{API}/dashboard?date_from={today.replace(day=1).isoformat()}&date_to={today.isoformat()}"
    before = float((await client.get(dash_url, headers=auth)).json()["expense"])
    resp = await client.post(f"{API}/investments/flows/convert", headers=auth,
                             json={"ids": [old_transfer["id"], old_expense["id"]]})
    assert resp.json() == {"converted": 2}

    flows = (await client.get(f"{API}/investments/flows?months=1", headers=auth)).json()
    month = flows["months"][-1]
    assert (month["applied"], month["redeemed"], month["rebalanced_out"], month["net"]) == (
        "1200.00", "0.00", "100.00", "1300.00")
    assert flows["candidates"] == 1  # o resgate ficou de fora da conversão

    # O "Dinheiro guardado" (R$ 200) saiu das despesas do mês.
    after = float((await client.get(dash_url, headers=auth)).json()["expense"])
    assert after == before - 200
    tx = (await client.get(f"{API}/transactions/{old_expense['id']}", headers=auth)).json()
    assert (tx["kind"], tx["investment_action"], tx["category"]) == ("investment", "application", None)


async def test_convert_ignores_other_workspaces(client, auth):
    from tests.test_groups import _user

    _, add = await _setup(client, auth)
    mine = await add("APLICACAO CDB", "-10.00", "transfer")
    other = await _user(client, "bia@porquinho.com.br", "Bia Lima")
    resp = await client.post(f"{API}/investments/flows/convert", headers=other, json={"ids": [mine["id"]]})
    assert resp.json() == {"converted": 0}
