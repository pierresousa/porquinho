from tests.test_groups import _group, _in, _invite, _user

API = "/api/v1"
PASSWORD = "senha-forte-123"


async def test_terms_profile_export_and_sessions(client, auth):
    me = (await client.get(f"{API}/auth/me", headers=auth)).json()["user"]
    assert me["needs_terms"] is False  # aceite registrado no cadastro

    updated = await client.patch(f"{API}/auth/me", json={"name": "Ana S. Lima"}, headers=auth)
    assert updated.status_code == 200 and updated.json()["name"] == "Ana S. Lima"

    data = (await client.get(f"{API}/auth/me/data.json", headers=auth)).json()
    assert data["conta"]["nome"] == "Ana S. Lima" and data["conta"]["termos_versao_aceita"]
    assert [e["tipo"] for e in data["espacos"]] == ["personal"]

    sessions = (await client.get(f"{API}/auth/sessions", headers=auth)).json()
    assert len(sessions) == 1 and sessions[0]["current"] is True
    assert (await client.delete(f"{API}/auth/sessions/{sessions[0]['id']}", headers=auth)).status_code == 204
    assert (await client.get(f"{API}/auth/sessions", headers=auth)).json() == []
    assert (await client.post(f"{API}/auth/accept-terms", headers=auth)).status_code == 204


async def test_delete_account_keeps_shared_data_for_others(client, auth):
    family = await _group(client, auth, "Família")
    invite = await _invite(client, _in(auth, family))
    bia = await _user(client, "bia.lgpd@porquinho.com.br", "Bia Lima")
    assert (await client.post(f"{API}/invites/{invite['token']}/accept", headers=bia)).status_code == 200

    # Divisão criada pela Ana no espaço pessoal, com a Bia participando.
    sid = (await client.post(f"{API}/splits", json={"name": "Viagem"}, headers=auth)).json()["id"]
    token = (await client.post(f"{API}/splits/{sid}/invites", headers=auth)).json()["token"]
    await client.post(f"{API}/split-invites/{token}/accept", json={}, headers=bia)
    await client.post(f"{API}/splits/{sid}/expenses", json={"description": "Pousada", "amount": "300.00"}, headers=auth)

    wrong = await client.post(f"{API}/auth/delete-account", json={"password": "errada-123"}, headers=auth)
    assert wrong.status_code == 403
    gone = await client.post(f"{API}/auth/delete-account", json={"password": PASSWORD}, headers=auth)
    assert gone.status_code == 204, gone.text
    assert (await client.get(f"{API}/auth/me", headers=auth)).status_code == 401

    # O grupo continua com a Bia, agora dona.
    me = (await client.get(f"{API}/auth/me", headers=bia)).json()
    group = next(w for w in me["workspaces"] if w["name"] == "Família")
    assert group["role"] == "owner"

    # A divisão continua para a Bia, sem o nome da Ana.
    split = (await client.get(f"{API}/splits/{sid}", headers=bia)).json()
    assert {p["name"] for p in split["participants"]} == {"Conta excluída", "Bia Lima"}
    assert split["total_spent"] == "300.00"

    # E-mail liberado: dá para criar a conta de novo.
    again = await client.post(f"{API}/auth/register",
                              json={"name": "Ana", "email": "ana@porquinho.com.br", "password": PASSWORD})
    assert again.status_code == 201, again.text
