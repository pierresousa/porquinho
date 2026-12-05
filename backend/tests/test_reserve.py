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


async def test_reserve_is_per_workspace(client, auth):
    await _move(client, auth, "deposit", "100.00")
    group = (await client.post(f"{API}/workspaces", json={"name": "Família"}, headers=auth)).json()["id"]
    data = (await client.get(f"{API}/investments/reserve", headers={**auth, "X-Workspace-Id": group})).json()
    assert data["balance"] == "0.00"


async def test_opening_balance_and_yield(client, auth):
    first = await client.post(f"{API}/investments/reserve/balance", json={"balance": "10000.00"}, headers=auth)
    assert first.status_code == 200, first.text
    data = first.json()
    assert data["balance"] == "10000.00" and data["movements"][0]["kind"] == "opening"

    await _move(client, auth, "deposit", "500.00")
    data = (await client.post(f"{API}/investments/reserve/balance", json={"balance": "10620.00"}, headers=auth)).json()
    assert data["balance"] == "10620.00"
    assert data["movements"][0]["kind"] == "yield" and data["movements"][0]["amount"] == "120.00"
    assert data["total_deposited"] == "10500.00" and data["total_yield"] == "120.00"


async def test_link_statement_entries(client, auth):
    acc = (await client.post(f"{API}/accounts", json={"name": "Nubank", "type": "checking"}, headers=auth)).json()["id"]
    today = dt.date.today()

    async def tx(description, amount, kind):
        resp = await client.post(
            f"{API}/transactions",
            json={"account_id": acc, "date": today.isoformat(), "description": description, "amount": amount,
                  "kind": kind},
            headers=auth,
        )
        return resp.json()["id"]

    rdb = await tx("Aplicação RDB", "-1000.00", "expense")
    market = await tx("Mercado Bom Preço", "-200.00", "expense")
    resgate = await tx("Resgate RDB", "300.00", "income")

    cands = (await client.get(f"{API}/investments/reserve/candidates", headers=auth)).json()
    by_id = {c["id"]: c for c in cands}
    assert by_id[rdb]["suggested"] and by_id[rdb]["direction"] == "deposit"
    assert by_id[resgate]["suggested"] and by_id[resgate]["direction"] == "withdraw"
    assert by_id[market]["suggested"] is False
    assert [c["suggested"] for c in cands][:2] == [True, True]

    early = await client.post(f"{API}/investments/reserve/link", json={"transaction_id": resgate}, headers=auth)
    assert early.status_code == 422  # resgate maior que o saldo

    linked = await client.post(f"{API}/investments/reserve/link", json={"transaction_id": rdb}, headers=auth)
    assert linked.status_code == 201, linked.text
    data = linked.json()
    assert data["balance"] == "1000.00"
    move = data["movements"][0]
    assert move["kind"] == "deposit" and move["transaction"]["description"] == "Aplicação RDB"

    # O lançamento deixou de ser despesa (virou investimento) e sumiu dos candidatos.
    tx_after = (await client.get(f"{API}/transactions", params={"q": "RDB"}, headers=auth)).json()
    kinds = {t["description"]: t["kind"] for t in tx_after["items"]}
    assert kinds["Aplicação RDB"] == "investment"
    assert rdb not in {c["id"] for c in (await client.get(f"{API}/investments/reserve/candidates", headers=auth)).json()}
    dup = await client.post(f"{API}/investments/reserve/link", json={"transaction_id": rdb}, headers=auth)
    assert dup.status_code == 422

    data = (await client.post(f"{API}/investments/reserve/link", json={"transaction_id": resgate}, headers=auth)).json()
    assert data["balance"] == "700.00" and data["movements"][0]["kind"] == "withdraw"

    # Desfazer o vínculo devolve o tipo original do lançamento.
    withdraw_id = data["movements"][0]["id"]
    assert (await client.delete(f"{API}/investments/reserve/movements/{withdraw_id}", headers=auth)).status_code == 204
    tx_after = (await client.get(f"{API}/transactions", params={"q": "Resgate"}, headers=auth)).json()
    assert tx_after["items"][0]["kind"] == "income"


async def test_past_entries_are_already_inside_the_informed_balance(client, auth):
    acc = (await client.post(f"{API}/accounts", json={"name": "Nubank", "type": "checking"}, headers=auth)).json()["id"]
    today = dt.date.today()
    past = today - dt.timedelta(days=10)
    tx = (await client.post(
        f"{API}/transactions",
        json={"account_id": acc, "date": past.isoformat(), "description": "Aplicação RDB", "amount": "-1500.00",
              "kind": "expense"},
        headers=auth,
    )).json()["id"]

    # Informa o saldo de hoje e DEPOIS vincula um aporte de 10 dias atrás: ele já está no saldo.
    await client.post(f"{API}/investments/reserve/balance", json={"balance": "12000.00"}, headers=auth)
    data = (await client.post(f"{API}/investments/reserve/link", json={"transaction_id": tx}, headers=auth)).json()
    assert data["balance"] == "12000.00"
    by_kind = {m["kind"]: m for m in data["movements"]}
    assert by_kind["deposit"]["included_in"] == today.isoformat()
    assert by_kind["opening"]["amount"] == "10500.00" and by_kind["opening"]["snapshot_balance"] == "12000.00"
    assert data["total_deposited"] == "12000.00" and data["total_yield"] == "0.00"

    # Um aporte depois da foto soma normalmente; nova foto vira rendimento.
    data = (await _move(client, auth, "deposit", "500.00")).json()
    assert data["balance"] == "12500.00"
    data = (await client.post(f"{API}/investments/reserve/balance", json={"balance": "12600.00"}, headers=auth)).json()
    assert data["balance"] == "12600.00" and data["total_yield"] == "100.00"
    assert data["total_deposited"] == "12500.00"

    # Um resgate antigo (antes das fotos) também não mexe no saldo atual.
    old = (await _move(client, auth, "withdraw", "300.00", date=past.isoformat())).json()
    assert old["balance"] == "12600.00"


async def test_shared_reserve_each_person_owns_a_part(client, auth):
    from tests.test_groups import _group, _in, _invite, _user

    ws = await _group(client, auth)
    invite = await _invite(client, _in(auth, ws))
    ana = _in(auth, ws)
    bia_auth = await _user(client, "bia@porquinho.com.br", "Bia Lima")
    assert (await client.post(f"{API}/invites/{invite['token']}/accept", headers=bia_auth)).status_code == 200
    bia = _in(bia_auth, ws)

    await client.post(f"{API}/investments/reserve/balance", json={"balance": "8000.00"}, headers=ana)
    data = (await client.post(f"{API}/investments/reserve/balance", json={"balance": "5000.00"}, headers=bia)).json()
    assert data["balance"] == "13000.00"
    holders = {h["name"]: h for h in data["holders"]}
    assert holders["Bia Lima"]["is_me"] and holders["Bia Lima"]["balance"] == "5000.00"
    assert holders["Ana Souza"]["balance"] == "8000.00" and holders["Ana Souza"]["share"] == "0.6154"
    # A Bia atualizar o saldo dela não mexe na parte da Ana (cada uma tem sua "foto").
    data = (await client.post(f"{API}/investments/reserve/balance", json={"balance": "5100.00"}, headers=bia)).json()
    assert data["balance"] == "13100.00" and data["total_yield"] == "100.00"

    # Tudo é visível para as duas, mas cada uma só altera a própria parte.
    seen_by_ana = (await client.get(f"{API}/investments/reserve", headers=ana)).json()
    assert {m["holder_name"] for m in seen_by_ana["movements"]} == {"Ana Souza", "Bia Lima"}
    bia_move = next(m for m in seen_by_ana["movements"] if m["holder_name"] == "Bia Lima")
    assert bia_move["mine"] is False
    denied = await client.delete(f"{API}/investments/reserve/movements/{bia_move['id']}", headers=ana)
    assert denied.status_code == 403

    # Resgate valida contra a parte de quem resgata.
    too_much = await _move(client, bia, "withdraw", "6000.00")
    assert too_much.status_code == 422
    ok = await _move(client, bia, "withdraw", "100.00")
    assert ok.json()["balance"] == "13000.00"
