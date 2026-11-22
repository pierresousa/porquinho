import datetime as dt
import uuid

from sqlalchemy import update

from app.core.db import SessionLocal
from app.modules.workspaces.models import WorkspaceInvite
from tests.conftest import register

API = "/api/v1"


async def _user(client, email, name="Pessoa"):
    client.cookies.clear()
    resp = await client.post(
        f"{API}/auth/register", json={"name": name, "email": email, "password": "senha-forte-123"}
    )
    assert resp.status_code == 201, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _in(headers, ws_id):
    return {**headers, "X-Workspace-Id": ws_id}


async def _group(client, auth, name="Família"):
    resp = await client.post(f"{API}/workspaces", json={"name": name}, headers=auth)
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def _invite(client, headers, **payload):
    resp = await client.post(f"{API}/workspaces/current/invites", json=payload, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


async def test_create_group_invite_and_share_data(client, auth):
    ws = await _group(client, auth)
    me = (await client.get(f"{API}/auth/me", headers=auth)).json()
    assert {w["type"] for w in me["workspaces"]} == {"personal", "group"}

    invite = await _invite(client, _in(auth, ws))
    info = (await client.get(f"{API}/invites/{invite['token']}")).json()  # público, sem login
    assert info == {**info, "workspace_name": "Família", "invited_by": "Ana", "status": "valid"}

    bia = await _user(client, "bia@porquinho.com.br", "Bia Lima")
    accepted = await client.post(f"{API}/invites/{invite['token']}/accept", headers=bia)
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["role"] == "member"

    # Bia lança no grupo; Ana vê, com o nome de quem lançou.
    acc = (await client.post(f"{API}/accounts", json={"name": "Conta família", "type": "checking"},
                             headers=_in(bia, ws))).json()["id"]
    await client.post(
        f"{API}/transactions",
        json={"account_id": acc, "date": "2026-11-01", "description": "Mercado", "amount": "-80.00",
              "kind": "expense"},
        headers=_in(bia, ws),
    )
    seen = (await client.get(f"{API}/transactions", headers=_in(auth, ws))).json()
    assert seen["total"] == 1
    assert seen["items"][0]["created_by"]["name"] == "Bia Lima"
    # O pessoal de cada um continua separado.
    assert (await client.get(f"{API}/transactions", headers=auth)).json()["total"] == 0

    members = (await client.get(f"{API}/workspaces/current/members", headers=_in(auth, ws))).json()
    assert [(m["name"], m["role"]) for m in members] == [("Ana Souza", "owner"), ("Bia Lima", "member")]

    # Link é de uso único.
    carla = await _user(client, "carla@porquinho.com.br")
    reused = await client.post(f"{API}/invites/{invite['token']}/accept", headers=carla)
    assert reused.status_code == 409


async def test_invite_rules(client, auth):
    ws = await _group(client, auth)
    restricted = await _invite(client, _in(auth, ws), email="bia@porquinho.com.br")
    revoked = await _invite(client, _in(auth, ws))
    expired = await _invite(client, _in(auth, ws))

    pending = (await client.get(f"{API}/workspaces/current/invites", headers=_in(auth, ws))).json()
    assert len(pending) == 3

    assert (await client.delete(f"{API}/workspaces/current/invites/{revoked['id']}",
                                headers=_in(auth, ws))).status_code == 204
    async with SessionLocal() as session:
        await session.execute(
            update(WorkspaceInvite)
            .where(WorkspaceInvite.id == uuid.UUID(expired["id"]))
            .values(expires_at=dt.datetime.now(dt.UTC) - dt.timedelta(minutes=1))
        )
        await session.commit()

    carla = await _user(client, "carla@porquinho.com.br")
    assert (await client.post(f"{API}/invites/{restricted['token']}/accept", headers=carla)).status_code == 403
    assert (await client.post(f"{API}/invites/{revoked['token']}/accept", headers=carla)).status_code == 409
    assert (await client.post(f"{API}/invites/{expired['token']}/accept", headers=carla)).status_code == 409
    assert (await client.get(f"{API}/invites/{expired['token']}")).json()["status"] == "expired"
    assert (await client.get(f"{API}/invites/token-que-nao-existe")).status_code == 404

    bia = await _user(client, "bia@porquinho.com.br")
    assert (await client.post(f"{API}/invites/{restricted['token']}/accept", headers=bia)).status_code == 200


async def test_permissions_roles_and_leaving(client, auth):
    ws = await _group(client, auth)
    bia = await _user(client, "bia@porquinho.com.br", "Bia")
    carla = await _user(client, "carla@porquinho.com.br", "Carla")
    for person in (bia, carla):
        token = (await _invite(client, _in(auth, ws)))["token"]
        assert (await client.post(f"{API}/invites/{token}/accept", headers=person)).status_code == 200
    members = (await client.get(f"{API}/workspaces/current/members", headers=_in(auth, ws))).json()
    ids = {m["name"]: m["user_id"] for m in members}

    # Membro comum não convida, não remove, não muda meta.
    assert (await client.post(f"{API}/workspaces/current/invites", json={}, headers=_in(bia, ws))).status_code == 403
    assert (await client.delete(f"{API}/workspaces/current/members/{ids['Carla']}",
                                headers=_in(bia, ws))).status_code == 403
    assert (await client.patch(f"{API}/workspaces/current", json={"savings_goal_pct": "10"},
                               headers=_in(bia, ws))).status_code == 403

    # Dono promove Bia a admin; admin convida e remove membro comum.
    assert (await client.patch(f"{API}/workspaces/current/members/{ids['Bia']}", json={"role": "admin"},
                               headers=_in(auth, ws))).status_code == 204
    assert (await client.post(f"{API}/workspaces/current/invites", json={}, headers=_in(bia, ws))).status_code == 201
    assert (await client.post(f"{API}/workspaces/current/invites", json={"role": "admin"},
                              headers=_in(bia, ws))).status_code == 403
    assert (await client.delete(f"{API}/workspaces/current/members/{ids['Carla']}",
                                headers=_in(bia, ws))).status_code == 204
    # Carla perdeu o acesso.
    assert (await client.get(f"{API}/workspaces/current", headers=_in(carla, ws))).status_code == 404

    # Ninguém remove o dono; o dono não "sai".
    assert (await client.delete(f"{API}/workspaces/current/members/{ids['Ana Souza']}",
                                headers=_in(bia, ws))).status_code == 403
    assert (await client.delete(f"{API}/workspaces/current/members/{ids['Ana Souza']}",
                                headers=_in(auth, ws))).status_code == 403
    # Bia sai sozinha.
    assert (await client.delete(f"{API}/workspaces/current/members/{ids['Bia']}",
                                headers=_in(bia, ws))).status_code == 204
    me = (await client.get(f"{API}/auth/me", headers=bia)).json()
    assert [w["type"] for w in me["workspaces"]] == ["personal"]


async def test_delete_group_and_personal_rules(client, auth):
    ws = await _group(client, auth, "Casa")
    acc = (await client.post(f"{API}/accounts", json={"name": "C", "type": "cash"},
                             headers=_in(auth, ws))).json()["id"]
    await client.post(
        f"{API}/transactions",
        json={"account_id": acc, "date": "2026-11-01", "description": "x", "amount": "-1.00", "kind": "expense"},
        headers=_in(auth, ws),
    )

    # Espaço pessoal não tem membros nem pode ser excluído.
    assert (await client.post(f"{API}/workspaces/current/invites", json={}, headers=auth)).status_code == 422
    assert (await client.request("DELETE", f"{API}/workspaces/current", json={"confirm_name": "Pessoal"},
                                 headers=auth)).status_code == 422

    wrong = await client.request("DELETE", f"{API}/workspaces/current", json={"confirm_name": "casa"},
                                 headers=_in(auth, ws))
    assert wrong.status_code == 422
    ok = await client.request("DELETE", f"{API}/workspaces/current", json={"confirm_name": "Casa"},
                              headers=_in(auth, ws))
    assert ok.status_code == 204
    assert (await client.get(f"{API}/workspaces/current", headers=_in(auth, ws))).status_code == 404

    # O grupo some, o pessoal continua.
    me = (await client.get(f"{API}/auth/me", headers=auth)).json()
    assert [w["type"] for w in me["workspaces"]] == ["personal"]


async def test_rename_group(client, auth):
    ws = await _group(client, auth)
    resp = await client.patch(f"{API}/workspaces/current", json={"name": "Família Sousa"}, headers=_in(auth, ws))
    assert resp.json()["name"] == "Família Sousa"


async def test_register_helper_still_works(client):
    assert (await register(client, email="x@porquinho.com.br")).status_code == 201
