from decimal import Decimal

from app.modules.dashboard.service import compute_goal

API = "/api/v1"
D = Decimal


def test_goal_rules():
    assert compute_goal(None, D("1000"), D("500")).status == "no_goal"
    assert compute_goal(D("25"), D("0"), D("100")).status == "no_income"

    ok = compute_goal(D("25"), D("1000"), D("500"))  # limite 750
    assert (ok.status, ok.spending_limit, ok.remaining) == ("on_track", D("750.00"), D("250.00"))
    assert ok.savings_rate == D("0.5000")

    risk = compute_goal(D("25"), D("1000"), D("700"))  # 93% do limite
    assert risk.status == "at_risk"

    over = compute_goal(D("25"), D("1000"), D("800"))
    assert (over.status, over.remaining) == ("over", D("0.00"))


async def _seed(client, auth):
    acc = (
        await client.post(f"{API}/accounts", json={"name": "Conta", "type": "checking"}, headers=auth)
    ).json()["id"]
    cats = {c["name"]: c["id"] for c in (await client.get(f"{API}/categories", headers=auth)).json()}

    async def tx(date, amount, kind, category=None, description="x"):
        resp = await client.post(
            f"{API}/transactions",
            json={"account_id": acc, "date": date, "description": description, "amount": amount,
                  "kind": kind, "category_id": cats.get(category)},
            headers=auth,
        )
        assert resp.status_code == 201, resp.text

    await tx("2026-11-05", "5000.00", "income", "Salário")
    await tx("2026-11-06", "-1000.00", "expense", "Moradia")
    await tx("2026-11-06", "-300.00", "expense", "Mercado")
    await tx("2026-11-07", "-200.00", "expense", "Mercado")
    await tx("2026-11-08", "50.00", "refund", "Mercado")  # estorno abate
    await tx("2026-11-09", "-99.00", "expense")  # sem categoria
    await tx("2026-11-10", "-2000.00", "card_payment")  # fora dos totais
    await tx("2026-10-05", "4000.00", "income", "Salário")
    await tx("2026-10-10", "-3500.00", "expense", "Viagem")


async def test_dashboard_summary(client, auth):
    await _seed(client, auth)
    resp = await client.get(
        f"{API}/dashboard",
        params={"date_from": "2026-11-01", "date_to": "2026-11-30", "months": 3},
        headers=auth,
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()

    assert D(data["income"]) == D("5000.00")
    assert D(data["expense"]) == D("1549.00")
    assert D(data["net"]) == D("3451.00")
    assert data["goal"]["status"] == "no_goal"

    names = [(s["category"]["name"] if s["category"] else None, D(s["amount"])) for s in data["by_category"]]
    assert names == [("Moradia", D("1000.00")), ("Mercado", D("450.00")), (None, D("99.00"))]
    assert abs(sum(D(s["share"]) for s in data["by_category"]) - 1) < D("0.001")

    assert [m["month"] for m in data["monthly"]] == ["2026-09", "2026-10", "2026-11"]
    sep, octo, nov = data["monthly"]
    assert D(sep["income"]) == 0 and sep["savings_rate"] is None
    assert D(octo["net"]) == D("500.00") and D(octo["savings_rate"]) == D("0.1250")
    assert D(nov["expense"]) == D("1549.00")

    assert len(data["daily"]) == 30
    assert D(data["daily"][5]["cumulative"]) == D("1300.00")  # dia 6
    assert D(data["daily"][-1]["cumulative"]) == D("1549.00")


async def test_savings_goal_update_and_status(client, auth):
    await _seed(client, auth)

    resp = await client.patch(f"{API}/workspaces/current", json={"savings_goal_pct": "25"}, headers=auth)
    assert resp.status_code == 200, resp.text
    assert D(resp.json()["savings_goal_pct"]) == D("25")

    params = {"date_from": "2026-11-01", "date_to": "2026-11-30"}
    goal = (await client.get(f"{API}/dashboard", params=params, headers=auth)).json()["goal"]
    assert goal["status"] == "on_track"
    assert D(goal["spending_limit"]) == D("3750.00")
    assert D(goal["remaining"]) == D("2201.00")

    october = {"date_from": "2026-10-01", "date_to": "2026-10-31"}
    assert (await client.get(f"{API}/dashboard", params=october, headers=auth)).json()["goal"]["status"] == "over"

    assert (await client.patch(f"{API}/workspaces/current", json={"savings_goal_pct": "120"},
                               headers=auth)).status_code == 422
    cleared = await client.patch(f"{API}/workspaces/current", json={"savings_goal_pct": None}, headers=auth)
    assert cleared.json()["savings_goal_pct"] is None
    renamed = await client.patch(f"{API}/workspaces/current", json={"name": "X"}, headers=auth)
    assert renamed.status_code == 422  # espaço pessoal


async def test_dashboard_defaults_to_current_month(client, auth):
    data = (await client.get(f"{API}/dashboard", headers=auth)).json()
    assert data["date_from"].endswith("-01")
    assert len(data["monthly"]) == 12
    assert D(data["income"]) == 0
