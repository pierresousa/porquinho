import datetime as dt

API = "/api/v1"


def _future(months: int = 12) -> str:
    today = dt.date.today()
    return dt.date(today.year + (today.month - 1 + months) // 12, (today.month - 1 + months) % 12 + 1, 1).isoformat()


async def test_goal_saved_in_reserve(client, auth):
    # Reserva com R$ 10 mil livres.
    await client.post(f"{API}/investments/reserve/movements", json={"kind": "opening", "amount": "10000.00",
                                                        "date": (dt.date.today() - dt.timedelta(days=5)).isoformat()}, headers=auth)
    goal = (await client.post(f"{API}/goals", json={"name": "Viagem", "target_amount": "6000.00",
                                                     "target_date": _future(), "in_reserve": True},
                              headers=auth)).json()["goals"][0]
    gid = goal["id"]
    assert goal["in_reserve"] is True and goal["saved_amount"] == "0.00"

    # Guardar no objetivo vira aporte na reserva, separado da parte de emergência.
    data = (await client.post(f"{API}/goals/{gid}/deposit", json={"amount": "2000.00"}, headers=auth)).json()
    [g] = data["goals"]
    assert (g["saved_amount"], g["reserve_amount"]) == ("2000.00", "2000.00")
    reserve = (await client.get(f"{API}/investments/reserve", headers=auth)).json()
    assert (reserve["balance"], reserve["earmarked"], reserve["free_balance"]) == ("12000.00", "2000.00", "10000.00")
    assert reserve["goals"][0]["name"] == "Viagem"
    assert any(m["goal_name"] == "Viagem" for m in reserve["movements"])

    # Aporte feito pela tela da reserva também conta no objetivo.
    resp = await client.post(f"{API}/investments/reserve/movements",
                             json={"kind": "deposit", "amount": "500.00", "goal_id": gid}, headers=auth)
    assert resp.status_code == 201, resp.text
    [g] = (await client.get(f"{API}/goals", headers=auth)).json()["goals"]
    assert g["saved_amount"] == "2500.00"

    # Não dá para resgatar do objetivo mais do que ele tem.
    too_much = await client.post(f"{API}/goals/{gid}/deposit", json={"amount": "-3000.00"}, headers=auth)
    assert too_much.status_code == 422
    data = (await client.post(f"{API}/goals/{gid}/deposit", json={"amount": "-500.00"}, headers=auth)).json()
    assert data["goals"][0]["saved_amount"] == "2000.00"
    assert (await client.get(f"{API}/investments/reserve", headers=auth)).json()["balance"] == "11500.00"

    # Apagar o objetivo devolve o dinheiro para a parte livre.
    assert (await client.delete(f"{API}/goals/{gid}", headers=auth)).status_code == 204
    reserve = (await client.get(f"{API}/investments/reserve", headers=auth)).json()
    assert (reserve["earmarked"], reserve["free_balance"]) == ("0.00", "11500.00")
