import datetime as dt

from app.modules.goals.service import months_left
from tests.test_planning_reports import _cats, _month

API = "/api/v1"


def test_months_left():
    assert months_left(dt.date(2026, 11, 29), dt.date(2027, 7, 1)) == 8
    assert months_left(dt.date(2026, 11, 29), dt.date(2026, 11, 30)) == 1


async def test_goals_fit_projection(client, auth):
    cats = await _cats(client, auth)
    empty = (await client.get(f"{API}/goals", headers=auth)).json()
    assert empty["goals"] == [] and "Crie um objetivo" in empty["text"]

    target = _month(10).replace(day=15)
    created = await client.post(f"{API}/goals", json={"name": "Viagem", "icon": "✈️", "target_amount": "6000.00",
                                                      "target_date": target.isoformat(), "saved_amount": "1000.00"},
                                headers=auth)
    assert created.status_code == 201, created.text
    data = created.json()
    [g] = data["goals"]
    assert (g["months_left"], g["monthly_needed"], g["status"]) == (10, "500.00", "on_track")
    assert data["fits"] is None and "Cadastre sua renda" in data["text"]  # sem renda, não dá para saber

    # Com renda de 3.000/mês e nenhum gasto, sobra tudo: cabe.
    await client.post(f"{API}/salary-promises", json={"description": "Salário", "amount": "3000.00",
                                                      "category_id": cats["Salário"]}, headers=auth)
    data = (await client.get(f"{API}/goals", headers=auth)).json()
    assert data["fits"] == "yes" and data["monthly_needed"] == "500.00"

    # Um objetivo grande demais não cabe.
    data = (await client.post(f"{API}/goals", json={"name": "Carro", "target_amount": "60000.00",
                                                    "target_date": _month(6).isoformat()}, headers=auth)).json()
    assert data["fits"] == "no"

    # Guardar até completar marca como alcançado.
    gid = g["id"]
    data = (await client.post(f"{API}/goals/{gid}/deposit", json={"amount": "5000.00"}, headers=auth)).json()
    viagem = next(x for x in data["goals"] if x["id"] == gid)
    assert viagem["status"] == "achieved" and viagem["achieved_at"] and viagem["progress"] == "1.0000"
    assert (await client.post(f"{API}/goals/{gid}/deposit", json={"amount": "-9000.00"}, headers=auth)).status_code == 422
    assert (await client.post(f"{API}/goals", json={"name": "x", "target_amount": "1.00",
                                                    "target_date": "2020-01-01"}, headers=auth)).status_code == 422
    assert (await client.delete(f"{API}/goals/{gid}", headers=auth)).status_code == 204
