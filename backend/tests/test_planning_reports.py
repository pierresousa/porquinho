import datetime as dt
from decimal import Decimal

from app.modules.salary.service import add_months

API = "/api/v1"
D = Decimal


def _month(offset: int) -> dt.date:
    return add_months(dt.date.today().replace(day=1), offset)


async def _account(client, auth):
    return (await client.post(f"{API}/accounts", json={"name": "Conta", "type": "checking"}, headers=auth)).json()["id"]


async def _cats(client, auth):
    return {c["name"]: c["id"] for c in (await client.get(f"{API}/categories", headers=auth)).json()}


async def _tx(client, auth, acc, day, amount, kind, description="Lançamento", **extra):
    resp = await client.post(
        f"{API}/transactions",
        json={"account_id": acc, "date": day.isoformat(), "description": description, "amount": amount,
              "kind": kind, **extra},
        headers=auth,
    )
    assert resp.status_code == 201, resp.text


async def test_bills_crud(client, auth):
    cats = await _cats(client, auth)
    created = await client.post(
        f"{API}/bills", json={"description": "Internet", "amount": "120.00", "day_of_month": 15,
                              "category_id": cats["Contas da casa"]}, headers=auth,
    )
    assert created.status_code == 201, created.text
    bill = created.json()
    assert bill["category"]["name"] == "Contas da casa" and bill["start_month"] == _month(0).isoformat()

    wrong = await client.post(
        f"{API}/bills", json={"description": "X", "amount": "1", "category_id": cats["Salário"]}, headers=auth
    )
    assert wrong.status_code == 422

    updated = await client.patch(f"{API}/bills/{bill['id']}", json={"amount": "130.00"}, headers=auth)
    assert updated.json()["amount"] == "130.00"
    assert len((await client.get(f"{API}/bills", headers=auth)).json()) == 1
    assert (await client.delete(f"{API}/bills/{bill['id']}", headers=auth)).status_code == 204
    assert (await client.get(f"{API}/bills", headers=auth)).json() == []


async def test_projection_combines_everything(client, auth):
    acc = await _account(client, auth)
    cats = await _cats(client, auth)
    await client.post(
        f"{API}/salary-promises",
        json={"description": "Salário", "amount": "8000.00", "category_id": cats["Salário"],
              "start_month": _month(-3).isoformat()},
        headers=auth,
    )
    # 5.000/mês nos 3 meses completos: aluguel, academia e moto (que a projeção conta à parte)
    # e 1.833,81 de gastos do dia a dia.
    for offset in (-3, -2, -1):
        month = _month(offset)
        await _tx(client, auth, acc, month.replace(day=10), "-2000.00", "expense", "PIX ALUGUEL")
        await _tx(client, auth, acc, month.replace(day=6), "-100.00", "expense", "SMARTFIT")
        await _tx(client, auth, acc, month.replace(day=11), "-1066.19", "expense", "DEB AUT FINANC")
        await _tx(client, auth, acc, month.replace(day=20), "-1833.81", "expense", "MERCADO")
    # Parcela 1/3 no mês passado → 2 parcelas: mês atual e próximo.
    await _tx(client, auth, acc, _month(-1).replace(day=3), "-300.00", "expense", "Sofá",
              installment_no=1, installment_total=3)
    await client.post(f"{API}/bills", json={"description": "Aluguel", "amount": "2000.00", "day_of_month": 10},
                      headers=auth)
    await client.post(
        f"{API}/bills",
        json={"description": "Academia", "amount": "100.00", "day_of_month": 5, "end_month": _month(2).isoformat()},
        headers=auth,
    )
    await client.post(f"{API}/bills", json={"description": "Seguro", "amount": "50.00", "day_of_month": 25,
                                            "end_month": _month(0).isoformat()}, headers=auth)
    await client.post(
        f"{API}/financings",
        json={"name": "Moto", "principal": "12000.00", "annual_rate": "12", "term_months": 12,
              "first_due": _month(-3).replace(day=10).isoformat()},
        headers=auth,
    )

    resp = await client.get(f"{API}/projection", params={"months": 6}, headers=auth)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    base = data["baseline"]
    assert base["average_expense"] == "5000.00" and base["months_used"] == 3
    assert base["bills_monthly"] == "2100.00" and base["financing_monthly"] == "1066.19"
    # Cada conta e prestação foi achada no extrato e saiu da média; o que sobra é o dia a dia.
    assert base["variable_estimate"] == "1833.81" and base["variable_source"] == "auto"
    d2d = base["day_to_day"]
    assert (d2d["total"], d2d["installments"], d2d["bills"], d2d["financing"]) == (
        "5100.00", "100.00", "2100.00", "1066.19")
    assert d2d["bills_found"] == ["Academia", "Aluguel"] and d2d["financing_found"] == ["Moto"]
    assert d2d["bills_missing"] == ["Seguro"]  # cadastrada, mas sem lançamento parecido: não sai da média

    m1, m2, m3 = data["months"][:3]
    assert m1["month"] == _month(1).strftime("%Y-%m")
    assert (m1["income"], m1["income_source"]) == ("8000.00", "promises")
    assert (m1["bills"], m1["installments"], m1["financing"]) == ("2100.00", "300.00", "1066.19")
    assert m1["expense"] == "5300.00" and m1["net"] == "2700.00"
    assert m2["installments"] == "0.00" and m2["expense"] == "5000.00"
    assert m3["bills"] == "2000.00"  # academia acabou
    assert m2["cumulative"] == str(D(m1["net"]) + D(m2["net"]))

    manual = (await client.get(f"{API}/projection", params={"months": 3, "variable": "500"}, headers=auth)).json()
    assert manual["baseline"]["variable_source"] == "manual" and manual["months"][0]["variable"] == "500.00"


async def test_projection_without_promises_uses_average_income(client, auth):
    acc = await _account(client, auth)
    await _tx(client, auth, acc, _month(-1).replace(day=5), "4000.00", "income")
    data = (await client.get(f"{API}/projection", params={"months": 3}, headers=auth)).json()
    assert data["months"][0]["income_source"] == "average" and data["months"][0]["income"] == "4000.00"


async def test_year_report(client, auth):
    acc = await _account(client, auth)
    cats = await _cats(client, auth)
    await _tx(client, auth, acc, dt.date(2025, 1, 5), "6000.00", "income", "Salário", category_id=cats["Salário"])
    await _tx(client, auth, acc, dt.date(2025, 1, 20), "-1500.00", "expense", "Mercado Bom Preço",
              category_id=cats["Mercado"])
    await _tx(client, auth, acc, dt.date(2025, 3, 2), "-500.00", "expense", "Mercado Bom Preço",
              category_id=cats["Mercado"])
    await _tx(client, auth, acc, dt.date(2025, 3, 4), "100.00", "refund", "Estorno", category_id=cats["Mercado"])
    await _tx(client, auth, acc, dt.date(2025, 3, 9), "-2000.00", "expense", "Passagem", category_id=cats["Viagem"])
    await _tx(client, auth, acc, dt.date(2025, 3, 10), "-999.00", "transfer", "Para poupança")
    await _tx(client, auth, acc, dt.date(2024, 12, 5), "3000.00", "income", "Salário")

    resp = await client.get(f"{API}/reports", params={"year": 2025}, headers=auth)
    assert resp.status_code == 200, resp.text
    r = resp.json()
    assert len(r["months"]) == 12
    assert (r["income"], r["expense"], r["net"]) == ("6000.00", "3900.00", "2100.00")
    assert r["months"][0]["net"] == "4500.00" and r["months"][2]["expense"] == "2400.00"
    assert r["best_month"] == "2025-01" and r["worst_month"] == "2025-03"
    assert r["monthly_expense_avg"] == "325.00"

    viagem, mercado = r["expense_by_category"]
    assert viagem["category"]["name"] == "Viagem" and viagem["total"] == "2000.00"
    assert mercado["total"] == "1900.00" and mercado["by_month"][0] == "1500.00" and mercado["by_month"][2] == "400.00"
    assert r["income_by_category"][0]["category"]["name"] == "Salário"
    assert {m["name"] for m in r["top_merchants"][:2]} == {"Passagem", "Mercado Bom Preço"}
    assert r["top_expenses"][0]["amount"] == "2000.00"
    assert r["previous"]["date_from"] == "2024-01-01" and r["previous"]["income"] == "3000.00"

    period = (await client.get(f"{API}/reports", params={"date_from": "2025-03-01", "date_to": "2025-03-31"},
                               headers=auth)).json()
    assert [m["month"] for m in period["months"]] == ["2025-03"] and period["expense"] == "2400.00"

    bad = await client.get(f"{API}/reports", params={"date_from": "2015-01-01", "date_to": "2025-12-31"}, headers=auth)
    assert bad.status_code == 422
