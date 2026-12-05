"""Contas que aparecem em mais de um espaço (Pessoal do titular e grupos compartilhados)."""

from tests.test_groups import API, _group, _in, _invite, _user


async def _join(client, owner_headers, ws, email, name):
    invite = await _invite(client, _in(owner_headers, ws))
    headers = await _user(client, email, name)
    assert (await client.post(f"{API}/invites/{invite['token']}/accept", headers=headers)).status_code == 200
    return headers


async def _account(client, headers, name, type_="checking"):
    resp = await client.post(f"{API}/accounts", json={"name": name, "type": type_}, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def _expense(client, headers, account, amount="-80.00", description="Mercado", date="2026-11-10"):
    resp = await client.post(f"{API}/transactions", headers=headers, json={
        "account_id": account, "date": date, "description": description, "amount": amount, "kind": "expense"})
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _txs(client, headers):
    return (await client.get(f"{API}/transactions", headers=headers)).json()


async def test_group_account_shows_in_owners_personal(client, auth):
    ws = await _group(client, auth)
    bia = await _join(client, auth, ws, "bia@porquinho.com.br", "Bia Lima")

    mine = await _account(client, _in(auth, ws), "Cartão da Ana", "credit_card")
    hers = await _account(client, _in(bia, ws), "Conta da Bia")
    await _expense(client, _in(auth, ws), mine, "-50.00")
    await _expense(client, _in(bia, ws), hers, "-30.00")

    # No Pessoal da Ana: só a conta dela do grupo, marcada como "do grupo Família".
    accounts = (await client.get(f"{API}/accounts", headers=auth)).json()
    assert [(a["name"], a["home"]["name"]) for a in accounts] == [("Cartão da Ana", "Família")]
    page = await _txs(client, auth)
    assert page["total"] == 1 and page["items"][0]["amount"] == "-50.00"
    dash = (await client.get(f"{API}/dashboard?date_from=2026-11-01&date_to=2026-11-30", headers=auth)).json()
    assert dash["expense"] == "50.00"

    # No grupo, tudo continua lá.
    assert (await _txs(client, _in(auth, ws)))["total"] == 2

    # Lançar pelo Pessoal numa conta do grupo: o lançamento aparece no grupo também.
    await _expense(client, auth, mine, "-20.00", "Padaria")
    assert (await _txs(client, _in(bia, ws)))["total"] == 3

    # Dados da conta (nome, titular) só se mudam no espaço onde ela mora.
    renamed = await client.patch(f"{API}/accounts/{mine}", json={"name": "Outro"}, headers=auth)
    assert renamed.status_code == 422 and "Família" in renamed.json()["detail"]
    limit = await client.patch(f"{API}/accounts/{mine}", json={"card_limit": "5000"}, headers=auth)
    assert limit.status_code == 200


async def test_share_personal_account_with_group(client, auth):
    ws = await _group(client, auth)
    bia = await _join(client, auth, ws, "bia@porquinho.com.br", "Bia Lima")
    acc = await _account(client, auth, "Nubank da Ana")
    tx = await _expense(client, auth, acc)

    assert (await _txs(client, _in(bia, ws)))["total"] == 0
    # Só o titular escolhe onde a conta aparece.
    denied = await client.put(f"{API}/accounts/{acc}/shares", json={"workspace_ids": [ws]}, headers=_in(bia, ws))
    assert denied.status_code == 404  # a Bia nem enxerga a conta ainda
    shared = await client.put(f"{API}/accounts/{acc}/shares", json={"workspace_ids": [ws]}, headers=auth)
    assert shared.status_code == 200, shared.text
    assert [w["name"] for w in shared.json()["shared_in"]] == ["Família"]

    # A Bia vê e pode corrigir; a mudança vale no Pessoal da Ana.
    page = await _txs(client, _in(bia, ws))
    assert page["total"] == 1
    cats = (await client.get(f"{API}/categories?kind=expense", headers=_in(bia, ws))).json()
    mercado = next(c for c in cats if c["name"] == "Mercado")
    changed = await client.patch(f"{API}/transactions/{tx['id']}", json={"category_id": mercado["id"]},
                                 headers=_in(bia, ws))
    assert changed.status_code == 200, changed.text
    again = (await client.get(f"{API}/transactions/{tx['id']}", headers=auth)).json()
    assert again["category"]["name"] == "Mercado"
    denied = await client.put(f"{API}/accounts/{acc}/shares", json={"workspace_ids": []}, headers=_in(bia, ws))
    assert denied.status_code == 403

    # Grupo do qual a pessoa não faz parte não vale.
    other = await _group(client, bia, "Viagem")
    bad = await client.put(f"{API}/accounts/{acc}/shares", json={"workspace_ids": [other]}, headers=auth)
    assert bad.status_code == 422

    # Parar de compartilhar: some do grupo, continua no Pessoal.
    await client.put(f"{API}/accounts/{acc}/shares", json={"workspace_ids": []}, headers=auth)
    assert (await _txs(client, _in(bia, ws)))["total"] == 0
    assert (await _txs(client, auth))["total"] == 1


async def test_leaving_group_hides_its_accounts_and_shares(client, auth):
    ws = await _group(client, auth)
    bia = await _join(client, auth, ws, "bia@porquinho.com.br", "Bia Lima")
    group_acc = await _account(client, _in(bia, ws), "Conta da Bia no grupo")
    await _expense(client, _in(bia, ws), group_acc)
    personal_acc = await _account(client, bia, "Pessoal da Bia")
    await _expense(client, bia, personal_acc, "-10.00")
    await client.put(f"{API}/accounts/{personal_acc}/shares", json={"workspace_ids": [ws]}, headers=bia)
    assert (await _txs(client, bia))["total"] == 2
    assert (await _txs(client, _in(auth, ws)))["total"] == 2

    me = (await client.get(f"{API}/auth/me", headers=bia)).json()["user"]
    assert (await client.delete(f"{API}/workspaces/current/members/{me['id']}",
                                headers=_in(bia, ws))).status_code == 204
    # A conta do grupo fica com o grupo; a pessoal some de lá.
    assert (await _txs(client, bia))["total"] == 1
    assert (await _txs(client, _in(auth, ws)))["total"] == 1


async def test_group_category_works_from_owners_personal(client, auth):
    """Categoria criada no grupo: dá para usar e perguntar pelo Pessoal, nas contas do grupo."""
    ws = await _group(client, auth)
    acc = await _account(client, _in(auth, ws), "Conta da casa da Ana")
    cat = await client.post(f"{API}/categories", json={"name": "Pet da casa", "kind": "expense"},
                            headers=_in(auth, ws))
    assert cat.status_code == 201, cat.text
    tx = await _expense(client, auth, acc, "-90.00", "Ração", "2026-11-12")
    changed = await client.patch(f"{API}/transactions/{tx['id']}", json={"category_id": cat.json()["id"]},
                                 headers=auth)
    assert changed.status_code == 200, changed.text
    assert changed.json()["category"]["name"] == "Pet da casa"
