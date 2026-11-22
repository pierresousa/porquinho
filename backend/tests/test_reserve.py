import datetime as dt

from app.modules.salary.service import add_months

API = "/api/v1"


def _month(offset: int) -> dt.date:
    return add_months(dt.date.today().replace(day=1), offset)


async def _spend(client, auth, monthly: str = "2000.00"):
    acc = (await client.post(f"{API}/accounts", json={"name": "C", "type": "checking"}, headers=auth)).json()["id"]
    for offset in (-2, -1):
        await client.post(
            f"{API}/transactions",
            json={"account_id": acc, "date": _month(offset).replace(day=5).isoformat(), "description": "Gastos",
                  "amount": f"-{monthly}", "kind": "expense"},
            headers=auth,
        )
    # Parcelas contam no gasto real da reserva.
    await client.post(
        f"{API}/transactions",
        json={"account_id": acc, "date": _month(-1).replace(day=6).isoformat(), "description": "TV",
              "amount": "-500.00", "kind": "expense", "installment_no": 1, "installment_total": 5},
        headers=auth,
    )


async def _move(client, auth, kind, amount, **extra):
    return await client.post(
        f"{API}/investments/reserve/movements", json={"kind": kind, "amount": amount, **extra}, headers=auth
    )


async def test_reserve_without_history(client, auth):
    data = (await client.get(f"{API}/investments/reserve", headers=auth)).json()
    assert data["status"] == "no_target"
    assert data["target_months"] == 6 and data["balance"] == "0.00"
    assert len(data["history"]) == 12


async def test_reserve_progress_and_movements(client, auth):
    await _spend(client, auth)
    data = (await client.get(f"{API}/investments/reserve", headers=auth)).json()
    # (2.000 + 2.500) / 2 meses = 2.250 por mês × 6 = 13.500
    assert data["monthly_expense"] == "2250.00" and data["expense_months_used"] == 2
    assert data["target_amount"] == "13500.00"

    resp = await _move(client, auth, "deposit", "9000.00", note="Aporte inicial")
    assert resp.status_code == 201, resp.text
    resp = await _move(client, auth, "withdraw", "1000.00", note="Conserto do carro")
    data = resp.json()
    assert data["balance"] == "8000.00"
    assert data["remaining"] == "5500.00"
    assert data["status"] == "building"
    assert data["months_covered"] == "3.6"
    assert data["progress"] == "0.5926"
    assert [m["amount"] for m in data["movements"]] == ["-1000.00", "9000.00"]
    assert data["history"][-1]["balance"] == "8000.00"

    assert (await _move(client, auth, "withdraw", "8000.01")).status_code == 422
    future = (dt.date.today() + dt.timedelta(days=10)).isoformat()
    assert (await _move(client, auth, "deposit", "1.00", date=future)).status_code == 422

    # Meta em meses e valor fixo.
    data = (await client.put(f"{API}/investments/reserve", json={"target_months": 3}, headers=auth)).json()
    assert data["target_amount"] == "6750.00" and data["status"] == "reached"
    data = (await client.put(f"{API}/investments/reserve",
                             json={"target_months": 3, "target_amount_override": "20000.00"}, headers=auth)).json()
    assert data["target_amount"] == "20000.00" and data["status"] == "building"

    # Excluir o aporte deixaria a reserva negativa.
    deposit_id = data["movements"][-1]["id"]
    assert (await client.delete(f"{API}/investments/reserve/movements/{deposit_id}", headers=auth)).status_code == 422
    withdraw_id = data["movements"][0]["id"]
    assert (await client.delete(f"{API}/investments/reserve/movements/{withdraw_id}", headers=auth)).status_code == 204


async def test_reserve_is_per_workspace_and_stocks_placeholder(client, auth):
    await _move(client, auth, "deposit", "100.00")
    group = (await client.post(f"{API}/workspaces", json={"name": "Família"}, headers=auth)).json()["id"]
    data = (await client.get(f"{API}/investments/reserve", headers={**auth, "X-Workspace-Id": group})).json()
    assert data["balance"] == "0.00"

    stocks = (await client.get(f"{API}/investments/stocks", headers=auth)).json()
    assert stocks["status"] == "coming_soon" and stocks["positions"] == []
