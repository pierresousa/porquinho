import datetime as dt

from tests.test_planning_reports import _account, _cats, _month, _tx

API = "/api/v1"


async def test_budgets_anomalies_and_month_close(client, auth):
    acc = await _account(client, auth)
    cats = await _cats(client, auth)
    food, market, salary = cats["Restaurantes e delivery"], cats["Mercado"], cats["Salário"]
    await client.patch(f"{API}/workspaces/current", json={"savings_goal_pct": "20"}, headers=auth)

    # Histórico: 3 meses com R$ 400 em restaurantes e R$ 1.000 em mercado.
    for offset in (-4, -3, -2):
        m = _month(offset)
        await _tx(client, auth, acc, m.replace(day=5), "-400.00", "expense", "IFOOD", category_id=food)
        await _tx(client, auth, acc, m.replace(day=8), "-1000.00", "expense", "MERCADO", category_id=market)
    # Mês passado: restaurantes dobrou; salário de 5.000.
    last = _month(-1)
    await _tx(client, auth, acc, last.replace(day=1), "5000.00", "income", "SALARIO", category_id=salary)
    await _tx(client, auth, acc, last.replace(day=5), "-800.00", "expense", "IFOOD", category_id=food)
    await _tx(client, auth, acc, last.replace(day=8), "-1000.00", "expense", "MERCADO", category_id=market)
    await _tx(client, auth, acc, last.replace(day=20), "-1500.00", "expense", "TV NOVA", category_id=market)

    # Orçamento: restaurantes até 600.
    assert (await client.put(f"{API}/budgets/{food}", json={"amount": "600.00"}, headers=auth)).status_code == 204
    assert (await client.put(f"{API}/budgets/{salary}", json={"amount": "1.00"}, headers=auth)).status_code == 422
    data = (await client.get(f"{API}/budgets", params={"month": last.strftime("%Y-%m")}, headers=auth)).json()
    [b] = data["budgets"]
    assert (b["spent"], b["status"], b["average"]) == ("800.00", "over", "400.00")
    assert data["current"] is False and data["suggestions"][0]["category"]["name"] == "Mercado"

    close = (await client.get(f"{API}/insights/month-close", params={"month": last.strftime("%Y-%m")},
                              headers=auth)).json()
    assert (close["income"], close["expense"], close["net"]) == ("5000.00", "3300.00", "1700.00")
    assert close["met_goal"] is True and "sobraram R$ 1.700,00" in close["headline"]
    assert [c["category"]["name"] for c in close["increases"]] == ["Mercado", "Restaurantes e delivery"]
    assert close["biggest"][0]["description"] == "TV NOVA"
    assert close["budgets_kept"] == 0 and close["budgets_over"][0]["category"]["name"] == "Restaurantes e delivery"

    # Fora do padrão no mês atual: restaurantes já passou da média.
    today = dt.date.today()
    await _tx(client, auth, acc, today, "-900.00", "expense", "RESTAURANTE", category_id=food)
    alerts = (await client.get(f"{API}/insights/anomalies", headers=auth)).json()
    assert alerts[0]["category"]["name"] == "Restaurantes e delivery" and alerts[0]["kind"] == "above"

    assert (await client.delete(f"{API}/budgets/{food}", headers=auth)).status_code == 204
