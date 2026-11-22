import datetime as dt
from decimal import Decimal

from app.modules.salary.service import add_months, installment_plan

API = "/api/v1"
D = Decimal


def test_installment_plan():
    assert installment_plan(D("1200"), 12, D("0")) == (D("100.00"), D("1200.00"))
    value, total = installment_plan(D("1200"), 12, D("2"))
    assert value == D("113.47") and total == D("1361.64")
    assert installment_plan(D("999.99"), 1, D("0")) == (D("999.99"), D("999.99"))


def _month(offset: int) -> dt.date:
    return add_months(dt.date.today().replace(day=1), offset)


async def _setup(client, auth, *, goal: str | None = "25", promise: bool = True):
    acc = (await client.post(f"{API}/accounts", json={"name": "Conta", "type": "checking"}, headers=auth)).json()["id"]
    cats = {c["name"]: c["id"] for c in (await client.get(f"{API}/categories", headers=auth)).json()}
    if promise:
        resp = await client.post(
            f"{API}/salary-promises",
            json={"description": "Salário", "amount": "5000.00", "day_of_month": 5, "category_id": cats["Salário"],
                  "start_month": _month(-6).isoformat()},
            headers=auth,
        )
        assert resp.status_code == 201, resp.text
    # Gasto típico: 3.000 por mês nos 3 meses completos anteriores.
    for offset in (-3, -2, -1):
        await client.post(
            f"{API}/transactions",
            json={"account_id": acc, "date": _month(offset).replace(day=10).isoformat(), "description": "Gastos",
                  "amount": "-3000.00", "kind": "expense"},
            headers=auth,
        )
    # Parcela 2/4 de 200 no mês passado → faltam 2 (mês atual e próximo).
    await client.post(
        f"{API}/transactions",
        json={"account_id": acc, "date": _month(-1).replace(day=3).isoformat(), "description": "Geladeira",
              "amount": "-200.00", "kind": "expense", "installment_no": 2, "installment_total": 4},
        headers=auth,
    )
    if goal is not None:
        await client.patch(f"{API}/workspaces/current", json={"savings_goal_pct": goal}, headers=auth)
    return acc, cats


async def _simulate(client, auth, **payload):
    resp = await client.post(f"{API}/simulator", json=payload, headers=auth)
    assert resp.status_code == 200, resp.text
    return resp.json()


async def test_salary_promise_crud(client, auth):
    cats = {c["name"]: c["id"] for c in (await client.get(f"{API}/categories", headers=auth)).json()}
    created = await client.post(
        f"{API}/salary-promises",
        json={"description": "PLR", "amount": "8000", "day_of_month": 28, "category_id": cats["PLR"],
              "start_month": "2027-02-15", "end_month": "2027-02-01"},
        headers=auth,
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["start_month"] == "2027-02-01"  # normalizado para o dia 1
    assert body["category"]["name"] == "PLR"

    wrong_cat = await client.post(
        f"{API}/salary-promises",
        json={"description": "X", "amount": "1", "category_id": cats["Mercado"]},
        headers=auth,
    )
    assert wrong_cat.status_code == 422
    bad_range = await client.post(
        f"{API}/salary-promises",
        json={"description": "X", "amount": "1", "start_month": "2027-03-01", "end_month": "2027-01-01"},
        headers=auth,
    )
    assert bad_range.status_code == 422

    pid = body["id"]
    patched = await client.patch(f"{API}/salary-promises/{pid}", json={"amount": "9000.00", "is_active": False},
                                 headers=auth)
    assert (patched.json()["amount"], patched.json()["is_active"]) == ("9000.00", False)
    assert (await client.delete(f"{API}/salary-promises/{pid}", headers=auth)).status_code == 204
    assert (await client.get(f"{API}/salary-promises", headers=auth)).json() == []


async def test_simulation_installments_tight_and_risky(client, auth):
    await _setup(client, auth)

    tight = await _simulate(client, auth, description="Notebook", total_amount="6000.00", mode="installments",
                            installments=6, horizon_months=12)
    assert tight["installment_value"] == "1000.00" and tight["interest_paid"] == "0.00"
    assert tight["baseline"]["average_expense"] == "3000.00"
    assert tight["baseline"]["committed_next_month"] == "200.00"
    first, second = tight["months"][1], tight["months"][2]
    assert (first["purchase"], first["committed"], first["free"]) == ("1000.00", "200.00", "800.00")
    assert second["free"] == "1000.00" and second["meets_goal"] is False  # 20% < meta 25%
    assert tight["months"][7]["purchase"] == "0.00"  # 6 parcelas: meses 1 a 6
    assert tight["verdict"] == "tight" and tight["months_below_goal"] == 6

    risky = await _simulate(client, auth, total_amount="12000.00", mode="installments", installments=3)
    assert risky["verdict"] == "risky"
    assert risky["first_negative_month"] == _month(1).strftime("%Y-%m")
    assert risky["months_negative"] == 3


async def test_simulation_comfortable_without_goal(client, auth):
    await _setup(client, auth, goal=None)
    ok = await _simulate(client, auth, total_amount="1200.00", mode="installments", installments=12,
                         monthly_interest_pct="0")
    assert ok["verdict"] == "comfortable"
    assert all(m["meets_goal"] is None for m in ok["months"])


async def test_simulation_cash(client, auth):
    await _setup(client, auth)
    tight = await _simulate(client, auth, total_amount="9000.00", mode="cash", current_balance="10000.00")
    assert tight["balance_after_purchase"] == "1000.00"
    # mês atual: 10.000 + (5.000 − 3.000 − 200 − 9.000)
    assert tight["months"][0]["balance"] == "2800.00"
    assert tight["verdict"] == "tight"

    risky = await _simulate(client, auth, total_amount="15000.00", mode="cash", current_balance="10000.00")
    assert risky["verdict"] == "risky"
    assert risky["first_negative_month"] == _month(0).strftime("%Y-%m")


async def test_simulation_without_promises_and_validation(client, auth):
    await _setup(client, auth, promise=False)
    result = await _simulate(client, auth, total_amount="100.00", mode="cash")
    assert result["verdict"] == "no_income"

    bad = await client.post(f"{API}/simulator", json={"total_amount": "100", "mode": "installments",
                                                     "installments": 1}, headers=auth)
    assert bad.status_code == 422
    past = await client.post(
        f"{API}/simulator",
        json={"total_amount": "100", "mode": "cash", "first_due_month": _month(-1).isoformat()},
        headers=auth,
    )
    assert past.status_code == 422


async def test_dashboard_uses_promised_income_before_salary_arrives(client, auth):
    acc, _ = await _setup(client, auth)
    today = dt.date.today()
    await client.post(
        f"{API}/transactions",
        json={"account_id": acc, "date": today.replace(day=1).isoformat(), "description": "Aluguel",
              "amount": "-1000.00", "kind": "expense"},
        headers=auth,
    )
    goal = (await client.get(f"{API}/dashboard", headers=auth)).json()["goal"]
    assert goal["income_basis"] == "promised"
    assert goal["expected_income"] == "5000.00"
    assert goal["spending_limit"] == "3750.00"
    assert goal["status"] == "on_track"
