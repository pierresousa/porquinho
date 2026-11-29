import datetime as dt
from decimal import Decimal as D
from types import SimpleNamespace

from app.modules.financing import payoff
from app.modules.financing.engine import State

API = "/api/v1"


def test_amortizing_beats_selic_when_financing_costs_more():
    sac = SimpleNamespace(system="sac", annual_rate=D("11.5"), index_monthly_pct=D("0.08"), monthly_fees=D("60"))
    state = State(D("250000"), 360, dt.date(2026, 12, 10), 25)
    s = {x.key: x for x in payoff.compare(sac, state, D("1000"), D("15"), D("15"), (D("20000"), D("560")))}
    assert s["amortize"].months < s["base"].months and s["amortize"].net_cost < s["invest"].net_cost
    assert s["fgts_amortize"].months < s["amortize"].months < s["fgts"].months < s["base"].months
    assert s["fgts_invest"].months < s["invest"].months  # o FGTS ajuda a quitar antes
    assert "Amortizar costuma ganhar" in payoff.verdict(sac, D("15"), D("15"))

    cheap = SimpleNamespace(system="price", annual_rate=D("9"), index_monthly_pct=D("0"), monthly_fees=D("0"))
    s = {x.key: x for x in payoff.compare(cheap, state, D("1000"), D("15"), D("15"), None)}
    assert s["invest"].net_cost < s["amortize"].net_cost  # Selic líquida acima do juro do financiamento
    assert "Juntar pode compensar" in payoff.verdict(cheap, D("15"), D("15"))


async def test_payoff_endpoint_fgts_down_payment_and_goods(client, auth):
    f = (await client.post(f"{API}/financings", json={
        "name": "Apartamento", "lender": "Caixa", "system": "sac", "principal": "300000.00", "annual_rate": "10",
        "term_months": 360, "first_due": "2026-06-10", "down_payment": "80000.00"}, headers=auth)).json()
    assert f["down_payment"] == "80000.00" and f["asset_value"] == "380000.00"
    assert D(f["total_cost"]) > D("380000")
    assert D(f["paid_principal"]) + D(f["paid_charges"]) == D(f["paid_so_far"])

    people = (await client.post(f"{API}/fgts", json={"name": "Pierre", "gross_salary": "8000.00",
                                                     "balance": "25000.00"}, headers=auth)).json()
    assert people[0]["monthly_deposit"] == "711.11"  # 8% × 13,33 salários ÷ 12

    resp = await client.post(f"{API}/financings/{f['id']}/payoff", json={"extra": "1500.00", "selic": "15"},
                             headers=auth)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    keys = [s["key"] for s in data["scenarios"]]
    assert keys == ["base", "amortize", "invest", "fgts", "fgts_amortize", "fgts_invest"]
    assert data["selic_source"] == "manual" and data["fgts_balance"] == "25000.00"
    assert sum(s["best"] for s in data["scenarios"]) == 1
    assert all(s["months_saved"] > 0 for s in data["scenarios"][1:])

    # Bens: apartamento ligado ao financiamento.
    goods = (await client.post(f"{API}/wealth/assets", json={
        "kind": "apartamento", "name": "Apartamento Fortaleza", "value": "420000.00", "purchase_value": "380000.00",
        "purchase_date": "2026-05-01", "financing_id": f["id"]}, headers=auth)).json()
    assert goods[0]["financing_name"] == "Apartamento" and D(goods[0]["financing_balance"]) <= D("300000")
    assert D(goods[0]["financing_paid"]) >= D("80000")  # entrada + amortizado
    wealth = (await client.get(f"{API}/wealth", headers=auth)).json()
    parts = {p["key"]: D(p["value"]) for p in wealth["parts"]}
    assert parts["goods"] == D("420000.00") and parts["paid"] == 0  # ligado ao bem: vale o bem
    assert D(wealth["total_without_debts"]) - D(wealth["total"]) == parts["debts"]
    ir = (await client.get(f"{API}/tax-report", params={"year": 2026}, headers=auth)).json()
    apt = next(a for a in ir["assets"] if a["name"] == "Apartamento Fortaleza")
    assert (apt["code"], apt["previous"], apt["current"]) == ("11", "0.00", "380000.00")
