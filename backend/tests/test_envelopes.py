import datetime as dt

from tests.test_planning_reports import _account, _cats, _tx

API = "/api/v1"


async def _dash(client, auth) -> dict:
    return (await client.get(f"{API}/dashboard", headers=auth)).json()


async def _env(client, auth) -> dict:
    return (await client.get(f"{API}/envelopes", headers=auth)).json()


async def test_envelope_deposit_spend_and_override(client, auth):
    acc = await _account(client, auth)
    cats = await _cats(client, auth)
    today = dt.date.today()
    resp = await client.post(f"{API}/envelopes", json={
        "name": "Manutenção da casa", "icon": "🏠", "target_amount": "3000.00", "monthly_amount": "200.00",
        "category_ids": [cats["Moradia"]]}, headers=auth)
    assert resp.status_code == 201, resp.text
    [env] = resp.json()["envelopes"]
    eid = env["id"]
    assert (env["balance"], env["missing_this_month"]) == ("0.00", "200.00")

    # Guardar conta como despesa do mês e aparece no extrato.
    resp = await client.post(f"{API}/envelopes/{eid}/deposit", json={"amount": "200.00"}, headers=auth)
    assert resp.status_code == 201, resp.text
    [env] = resp.json()["envelopes"]
    assert (env["balance"], env["deposited_this_month"], env["missing_this_month"]) == ("200.00", "200.00", "0.00")
    assert (await _dash(client, auth))["expense"] == "200.00"
    items = (await client.get(f"{API}/transactions", headers=auth)).json()["items"]
    assert any(t["description"].startswith("Caixinha Manutenção da casa") and t["envelope"]["id"] == eid for t in items)
    # A conta virtual não aparece na lista de contas.
    assert all(a["type"] != "envelope" for a in (await client.get(f"{API}/accounts", headers=auth)).json())

    # Gasto da categoria sai da caixinha: fica fora do mês e ela pode ficar negativa.
    await _tx(client, auth, acc, today, "-350.00", "expense", "Encanador", category_id=cats["Moradia"])
    tx = next(t for t in (await client.get(f"{API}/transactions", headers=auth)).json()["items"]
              if t["description"] == "Encanador")
    assert (tx["kind"], tx["envelope"]["id"]) == ("fund", eid)
    assert (await _dash(client, auth))["expense"] == "200.00"
    assert (await _env(client, auth))["envelopes"][0]["balance"] == "-150.00"
    assert (await client.get(f"{API}/wealth", headers=auth)).json()["envelopes"] == "-150.00"

    # À mão: este gasto não sai da caixinha (volta para o mês)…
    resp = await client.put(f"{API}/transactions/{tx['id']}/envelope", json={"envelope_id": None}, headers=auth)
    assert resp.status_code == 200 and resp.json()["kind"] == "expense"
    assert (await _dash(client, auth))["expense"] == "550.00"
    # …e de volta à regra automática.
    resp = await client.put(f"{API}/transactions/{tx['id']}/envelope", json={"envelope_id": None, "auto": True},
                            headers=auth)
    assert resp.json()["kind"] == "fund"

    # Retirar sem gastar devolve ao mês.
    await client.post(f"{API}/envelopes/{eid}/withdraw", json={"amount": "50.00"}, headers=auth)
    assert (await _env(client, auth))["envelopes"][0]["balance"] == "-200.00"
    assert (await _dash(client, auth))["expense"] == "150.00"

    # Projeção conta o valor sugerido por mês.
    proj = (await client.get(f"{API}/projection", headers=auth)).json()
    assert proj["baseline"]["envelopes_monthly"] == "200.00" and proj["months"][0]["envelopes"] == "200.00"

    # A mesma categoria não pode estar em duas caixinhas.
    clash = await client.post(f"{API}/envelopes", json={"name": "Outra", "category_ids": [cats["Moradia"]]},
                              headers=auth)
    assert clash.status_code == 409

    # Encerrar: os gastos que ela pagou continuam fora do mês.
    assert (await client.delete(f"{API}/envelopes/{eid}", headers=auth)).status_code == 204
    assert (await _env(client, auth))["envelopes"] == []
    assert (await _dash(client, auth))["expense"] == "150.00"


async def test_review_lists_envelopes_to_fill(client, auth):
    await client.post(f"{API}/envelopes", json={"name": "Presentes", "monthly_amount": "100.00"}, headers=auth)
    review = (await client.get(f"{API}/insights/review", headers=auth)).json()
    assert [(e["name"], e["missing"]) for e in review["envelopes"]] == [("Presentes", "100.00")]


async def test_edit_and_delete_moves_with_date(client, auth):
    data = (await client.post(f"{API}/envelopes", json={"name": "Carro", "monthly_amount": "1000.00"},
                              headers=auth)).json()
    eid = data["envelopes"][0]["id"]
    last_month = (dt.date.today().replace(day=1) - dt.timedelta(days=1)).replace(day=10)
    data = (await client.post(f"{API}/envelopes/{eid}/deposit",
                              json={"amount": "6000.00", "date": last_month.isoformat()}, headers=auth)).json()
    env = data["envelopes"][0]
    # Guardado no mês passado: não conta como "guardado este mês".
    assert (env["balance"], env["deposited_this_month"]) == ("6000.00", "0.00")
    move = env["recent"][0]
    assert (move["date"], move["kind"]) == (last_month.isoformat(), "deposit")

    data = (await client.patch(f"{API}/envelopes/{eid}/moves/{move['id']}",
                               json={"amount": "5000.00", "date": dt.date.today().isoformat()}, headers=auth)).json()
    env = data["envelopes"][0]
    assert (env["balance"], env["deposited_this_month"], env["missing_this_month"]) == ("5000.00", "5000.00", "0.00")

    data = (await client.post(f"{API}/envelopes/{eid}/withdraw", json={"amount": "500.00"}, headers=auth)).json()
    withdraw = next(m for m in data["envelopes"][0]["recent"] if m["kind"] == "withdraw")
    data = (await client.patch(f"{API}/envelopes/{eid}/moves/{withdraw['id']}", json={"amount": "300.00"},
                               headers=auth)).json()
    assert data["envelopes"][0]["balance"] == "4700.00"

    data = (await client.delete(f"{API}/envelopes/{eid}/moves/{move['id']}", headers=auth)).json()
    assert data["envelopes"][0]["balance"] == "-300.00"
    # Gasto pago pela caixinha não é editável por aqui.
    assert (await client.delete(f"{API}/envelopes/{eid}/moves/{eid}", headers=auth)).status_code == 404


async def test_purge_envelope_as_if_never_existed(client, auth):
    acc = await _account(client, auth)
    cats = await _cats(client, auth)
    today = dt.date.today()
    before = (await _dash(client, auth))["expense"]
    created = await client.post(f"{API}/envelopes", json={"name": "Por engano", "category_ids": [cats["Moradia"]],
                                                          "start_date": today.replace(day=1).isoformat()},
                                headers=auth)
    eid = created.json()["envelopes"][0]["id"]
    await client.post(f"{API}/envelopes/{eid}/deposit", json={"amount": "300.00"}, headers=auth)
    await _tx(client, auth, acc, today, "-120.00", "expense", "Conserto", category_id=cats["Moradia"])
    assert (await _env(client, auth))["envelopes"][0]["balance"] == "180.00"

    assert (await client.delete(f"{API}/envelopes/{eid}?purge=true", headers=auth)).status_code == 204
    assert (await _env(client, auth))["envelopes"] == []
    # O depósito sumiu e o conserto voltou a ser uma despesa comum do mês.
    expense = (await _dash(client, auth))["expense"]
    assert float(expense) == float(before) + 120
    txs = (await client.get(f"{API}/transactions", headers=auth)).json()["items"]
    conserto = next(t for t in txs if t["description"] == "Conserto")
    assert conserto["kind"] == "expense" and conserto["envelope"] is None
    assert not any(t["description"].startswith("Caixinha") for t in txs)
    assert (await client.delete(f"{API}/envelopes/{eid}?purge=true", headers=auth)).status_code == 404


async def test_target_date_sets_monthly_amount(client, auth):
    today = dt.date.today()
    m = today.month - 1 + 5
    target = dt.date(today.year + m // 12, m % 12 + 1, 1)  # 6 meses contando o atual
    resp = await client.post(f"{API}/envelopes", headers=auth, json={
        "name": "Viagem", "category_ids": [], "target_amount": "1200.00", "target_date": target.isoformat()})
    assert resp.status_code == 201, resp.text
    env = resp.json()["envelopes"][0]
    assert (env["months_left"], env["needed_per_month"], env["missing_this_month"], env["on_track"]) == (
        6, "200.00", "200.00", None)

    await client.post(f"{API}/envelopes/{env['id']}/deposit", json={"amount": "200.00"}, headers=auth)
    env = (await _env(client, auth))["envelopes"][0]
    assert (env["needed_per_month"], env["missing_this_month"]) == ("200.00", "0.00")

    # Sugestão mensal menor que o necessário: fora do ritmo.
    resp = await client.patch(f"{API}/envelopes/{env['id']}", json={"monthly_amount": "100.00"}, headers=auth)
    env = resp.json()["envelopes"][0]
    assert env["on_track"] is False

    # Tirar a data; e data sem alvo não vale.
    resp = await client.patch(f"{API}/envelopes/{env['id']}", json={"target_date": None}, headers=auth)
    assert resp.json()["envelopes"][0]["target_date"] is None
    bad = await client.post(f"{API}/envelopes", headers=auth, json={
        "name": "Sem alvo", "category_ids": [], "target_date": target.isoformat()})
    assert bad.status_code == 422
