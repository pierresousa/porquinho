from decimal import Decimal

from tests.conftest import register

API = "/api/v1"


async def _account(client, auth, name="Nubank", type_="checking", institution="nubank"):
    resp = await client.post(
        f"{API}/accounts", json={"name": name, "type": type_, "institution": institution}, headers=auth
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _category_id(client, auth, kind, name):
    cats = (await client.get(f"{API}/categories", params={"kind": kind}, headers=auth)).json()
    return next(c["id"] for c in cats if c["name"] == name)


async def _tx(client, auth, **payload):
    return await client.post(f"{API}/transactions", json=payload, headers=auth)


# ---------------------------------------------------------------- contas


async def test_accounts_crud(client, auth):
    acc = await _account(client, auth)
    assert acc["type"] == "checking"

    listed = (await client.get(f"{API}/accounts", headers=auth)).json()
    assert [a["id"] for a in listed] == [acc["id"]]

    renamed = await client.patch(f"{API}/accounts/{acc['id']}", json={"name": "Nu conta"}, headers=auth)
    assert renamed.json()["name"] == "Nu conta"

    assert (await client.delete(f"{API}/accounts/{acc['id']}", headers=auth)).status_code == 204
    assert (await client.get(f"{API}/accounts", headers=auth)).json() == []
    archived = (await client.get(f"{API}/accounts?include_archived=true", headers=auth)).json()
    assert archived[0]["archived_at"] is not None


async def test_account_validation(client, auth):
    resp = await client.post(f"{API}/accounts", json={"name": "X", "type": "poupanca"}, headers=auth)
    assert resp.status_code == 422


# ---------------------------------------------------------------- categorias


async def test_system_categories_are_listed(client, auth):
    income = (await client.get(f"{API}/categories", params={"kind": "income"}, headers=auth)).json()
    names = {c["name"] for c in income}
    assert {"Salário", "PLR", "Hora Extra", "Atividade Extra"} <= names
    assert all(c["is_system"] for c in income)


async def test_custom_category_lifecycle(client, auth):
    resp = await client.post(
        f"{API}/categories", json={"kind": "expense", "name": "Academia", "icon": "🏋️"}, headers=auth
    )
    assert resp.status_code == 201
    cat = resp.json()
    assert cat["is_system"] is False

    dup = await client.post(f"{API}/categories", json={"kind": "expense", "name": "academia"}, headers=auth)
    assert dup.status_code == 409

    clash_system = await client.post(
        f"{API}/categories", json={"kind": "expense", "name": "MERCADO"}, headers=auth
    )
    assert clash_system.status_code == 409

    patched = await client.patch(f"{API}/categories/{cat['id']}", json={"color": "#123abc"}, headers=auth)
    assert patched.json()["color"] == "#123abc"

    assert (await client.delete(f"{API}/categories/{cat['id']}", headers=auth)).status_code == 204
    names = {c["name"] for c in (await client.get(f"{API}/categories", headers=auth)).json()}
    assert "Academia" not in names


async def test_system_category_is_read_only(client, auth):
    mercado = await _category_id(client, auth, "expense", "Mercado")
    resp = await client.patch(f"{API}/categories/{mercado}", json={"name": "Feira"}, headers=auth)
    assert resp.status_code == 403
    assert (await client.delete(f"{API}/categories/{mercado}", headers=auth)).status_code == 403


# ---------------------------------------------------------------- transações


async def test_transaction_create_list_and_totals(client, auth):
    acc = await _account(client, auth)
    salario = await _category_id(client, auth, "income", "Salário")
    mercado = await _category_id(client, auth, "expense", "Mercado")

    r1 = await _tx(client, auth, account_id=acc["id"], date="2026-11-05", description="Salário",
                   amount="5000.00", kind="income", category_id=salario)
    assert r1.status_code == 201, r1.text
    body = r1.json()
    assert body["account"]["name"] == "Nubank"
    assert body["category"]["name"] == "Salário"
    assert body["created_by"]["name"] == "Ana Souza"
    assert body["categorization_source"] == "manual"

    await _tx(client, auth, account_id=acc["id"], date="2026-11-10", description="Pão de Açúcar",
              amount="-350.40", kind="expense", category_id=mercado)
    await _tx(client, auth, account_id=acc["id"], date="2026-11-12", description="Estorno mercado",
              amount="50.40", kind="refund", category_id=mercado)
    # Pagamento de fatura não entra nos totais.
    await _tx(client, auth, account_id=acc["id"], date="2026-11-15", description="Pagamento de fatura",
              amount="-1200.00", kind="card_payment")
    # Fora do período filtrado.
    await _tx(client, auth, account_id=acc["id"], date="2026-10-30", description="Outubro",
              amount="-10.00", kind="expense")

    page = (await client.get(
        f"{API}/transactions",
        params={"date_from": "2026-11-01", "date_to": "2026-11-30"},
        headers=auth,
    )).json()
    assert page["total"] == 4
    assert [t["date"] for t in page["items"]] == ["2026-11-15", "2026-11-12", "2026-11-10", "2026-11-05"]
    assert Decimal(page["totals"]["income"]) == Decimal("5000.00")
    assert Decimal(page["totals"]["expense"]) == Decimal("300.00")
    assert Decimal(page["totals"]["net"]) == Decimal("4700.00")


async def test_transaction_filters(client, auth):
    acc = await _account(client, auth)
    await _tx(client, auth, account_id=acc["id"], date="2026-11-01", description="Uber *Trip",
              amount="-12.55", kind="expense")
    await _tx(client, auth, account_id=acc["id"], date="2026-11-02", description="iFood 100%",
              amount="-40.00", kind="expense")

    search = (await client.get(f"{API}/transactions", params={"q": "uber"}, headers=auth)).json()
    assert [t["description"] for t in search["items"]] == ["Uber *Trip"]

    literal_percent = (await client.get(f"{API}/transactions", params={"q": "100%"}, headers=auth)).json()
    assert literal_percent["total"] == 1

    uncategorized = (await client.get(f"{API}/transactions", params={"uncategorized": "true"}, headers=auth)).json()
    assert uncategorized["total"] == 2

    paged = (await client.get(f"{API}/transactions", params={"limit": 1, "offset": 1}, headers=auth)).json()
    assert paged["total"] == 2 and len(paged["items"]) == 1


async def test_transaction_validation(client, auth):
    acc = await _account(client, auth)
    salario = await _category_id(client, auth, "income", "Salário")
    base = {"account_id": acc["id"], "date": "2026-11-01", "description": "X"}

    assert (await _tx(client, auth, **base, amount="10.00", kind="expense")).status_code == 422
    assert (await _tx(client, auth, **base, amount="-10.00", kind="income")).status_code == 422
    assert (await _tx(client, auth, **base, amount="0", kind="transfer")).status_code == 422
    assert (await _tx(client, auth, **base, amount="-10.00", kind="expense",
                      installment_no=3)).status_code == 422
    assert (await _tx(client, auth, **base, amount="-10.00", kind="expense",
                      installment_no=4, installment_total=3)).status_code == 422
    # Categoria de ganho numa despesa.
    mismatch = await _tx(client, auth, **base, amount="-10.00", kind="expense", category_id=salario)
    assert mismatch.status_code == 422
    assert "categoria" in mismatch.json()["detail"].lower()


async def test_transaction_update_and_delete(client, auth):
    acc = await _account(client, auth)
    mercado = await _category_id(client, auth, "expense", "Mercado")
    tx = (await _tx(client, auth, account_id=acc["id"], date="2026-11-01", description="Compra",
                    amount="-99.90", kind="expense", installment_no=1, installment_total=10)).json()
    assert tx["categorization_source"] == "none"

    upd = await client.patch(f"{API}/transactions/{tx['id']}",
                             json={"category_id": mercado, "notes": "1ª parcela"}, headers=auth)
    assert upd.status_code == 200, upd.text
    assert upd.json()["category"]["name"] == "Mercado"
    assert upd.json()["categorization_source"] == "manual"

    # Virar transferência remove a categoria automaticamente.
    as_transfer = await client.patch(f"{API}/transactions/{tx['id']}", json={"kind": "transfer"}, headers=auth)
    assert as_transfer.status_code == 200, as_transfer.text
    assert as_transfer.json()["category"] is None

    # Sinal incoerente na edição.
    bad = await client.patch(f"{API}/transactions/{tx['id']}",
                             json={"kind": "income", "amount": "-5.00"}, headers=auth)
    assert bad.status_code == 422

    assert (await client.delete(f"{API}/transactions/{tx['id']}", headers=auth)).status_code == 204
    assert (await client.get(f"{API}/transactions/{tx['id']}", headers=auth)).status_code == 404
    assert (await client.get(f"{API}/transactions", headers=auth)).json()["total"] == 0


async def test_workspace_isolation(client, auth):
    acc = await _account(client, auth)
    tx = (await _tx(client, auth, account_id=acc["id"], date="2026-11-01", description="Ana",
                    amount="-1.00", kind="expense")).json()

    client.cookies.clear()
    bia_token = (await register(client, email="bia@porquinho.com.br")).json()["access_token"]
    bia = {"Authorization": f"Bearer {bia_token}"}

    assert (await client.get(f"{API}/accounts", headers=bia)).json() == []
    assert (await client.get(f"{API}/transactions", headers=bia)).json()["total"] == 0
    assert (await client.get(f"{API}/transactions/{tx['id']}", headers=bia)).status_code == 404
    # Bia não pode lançar na conta da Ana.
    stolen = await _tx(client, bia, account_id=acc["id"], date="2026-11-01", description="X",
                       amount="-1.00", kind="expense")
    assert stolen.status_code == 404


async def test_investment_kind_stays_out_of_month_totals(client, auth):
    acc = (await client.post(f"{API}/accounts", json={"name": "Conta", "type": "checking"}, headers=auth)).json()["id"]

    async def add(amount, kind, description, **extra):
        resp = await client.post(f"{API}/transactions", headers=auth, json={
            "account_id": acc, "date": "2026-11-10", "description": description, "amount": amount, "kind": kind,
            **extra})
        assert resp.status_code == 201, resp.text
        return resp.json()

    await add("5000.00", "income", "Salário")
    app = await add("-2000.00", "investment", "Aplicação CDB")
    red = await add("500.00", "investment", "Resgate CDB")
    reb = await add("-800.00", "investment", "Troca de fundo", investment_action="rebalance")
    assert (app["investment_action"], red["investment_action"], reb["investment_action"]) == (
        "application", "redemption", "rebalance")
    # "Aplicação" com valor de entrada não combina: vale o sinal.
    odd = await add("100.00", "investment", "Ajuste", investment_action="application")
    assert odd["investment_action"] == "redemption"

    dash = (await client.get(f"{API}/dashboard?date_from=2026-11-01&date_to=2026-11-30", headers=auth)).json()
    assert dash["income"] == "5000.00" and dash["expense"] == "0.00"

    # Investimento não tem categoria; virar despesa tira a ação.
    with_cat = await client.post(f"{API}/transactions", headers=auth, json={
        "account_id": acc, "date": "2026-11-10", "description": "x", "amount": "-1.00", "kind": "investment",
        "category_id": (await client.get(f"{API}/categories?kind=expense", headers=auth)).json()[0]["id"]})
    assert with_cat.status_code == 422
    changed = await client.patch(f"{API}/transactions/{app['id']}", json={"kind": "expense"}, headers=auth)
    assert changed.json()["investment_action"] is None
