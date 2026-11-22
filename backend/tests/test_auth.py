import uuid

from app.core.config import get_settings
from app.modules.auth.router import REFRESH_COOKIE, REFRESH_COOKIE_PATH
from tests.conftest import register

DOMAIN = "api.porquinho.test"


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _use_refresh_cookie(client, value: str) -> None:
    client.cookies.clear()
    client.cookies.set(REFRESH_COOKIE, value, domain=DOMAIN, path=REFRESH_COOKIE_PATH)


async def test_health(client):
    resp = await client.get("/api/v1/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


async def test_register_creates_personal_workspace(client):
    resp = await register(client)
    assert resp.status_code == 201
    body = resp.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["email"] == "ana@porquinho.com.br"
    assert REFRESH_COOKIE in resp.cookies

    me = await client.get("/api/v1/auth/me", headers=_auth(body["access_token"]))
    assert me.status_code == 200
    workspaces = me.json()["workspaces"]
    assert len(workspaces) == 1
    assert workspaces[0]["type"] == "personal"
    assert workspaces[0]["role"] == "owner"


async def test_register_duplicate_email_is_case_insensitive(client):
    assert (await register(client, email="ana@porquinho.com.br")).status_code == 201
    resp = await register(client, email="ANA@Porquinho.com.br")
    assert resp.status_code == 409


async def test_register_validates_password_length(client):
    resp = await register(client, password="curta")
    assert resp.status_code == 422


async def test_login(client):
    await register(client)
    wrong = await client.post(
        "/api/v1/auth/login", json={"email": "ana@porquinho.com.br", "password": "errada-123"}
    )
    assert wrong.status_code == 401

    unknown = await client.post(
        "/api/v1/auth/login", json={"email": "ninguem@porquinho.com.br", "password": "qualquer-1"}
    )
    assert unknown.status_code == 401

    ok = await client.post(
        "/api/v1/auth/login", json={"email": "Ana@Porquinho.com.br", "password": "senha-forte-123"}
    )
    assert ok.status_code == 200
    assert ok.json()["access_token"]


async def test_me_requires_token(client):
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    bad = await client.get("/api/v1/auth/me", headers=_auth("nao-e-um-jwt"))
    assert bad.status_code == 401


async def test_refresh_rotates_token(client):
    first = await register(client)
    rt1 = first.cookies[REFRESH_COOKIE]

    resp = await client.post("/api/v1/auth/refresh")
    assert resp.status_code == 200
    rt2 = resp.cookies[REFRESH_COOKIE]
    assert rt2 != rt1

    me = await client.get("/api/v1/auth/me", headers=_auth(resp.json()["access_token"]))
    assert me.status_code == 200


async def test_refresh_reuse_inside_grace_window_does_not_revoke(client):
    first = await register(client)
    rt1 = first.cookies[REFRESH_COOKIE]
    rt2 = (await client.post("/api/v1/auth/refresh")).cookies[REFRESH_COOKIE]

    _use_refresh_cookie(client, rt1)
    raced = await client.post("/api/v1/auth/refresh")
    assert raced.status_code == 401

    _use_refresh_cookie(client, rt2)
    assert (await client.post("/api/v1/auth/refresh")).status_code == 200


async def test_refresh_reuse_after_grace_revokes_family(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "refresh_reuse_grace_seconds", -1)
    first = await register(client)
    rt1 = first.cookies[REFRESH_COOKIE]
    rt2 = (await client.post("/api/v1/auth/refresh")).cookies[REFRESH_COOKIE]

    _use_refresh_cookie(client, rt1)
    assert (await client.post("/api/v1/auth/refresh")).status_code == 401

    # O token legítimo mais novo também morreu (família revogada).
    _use_refresh_cookie(client, rt2)
    assert (await client.post("/api/v1/auth/refresh")).status_code == 401


async def test_logout_revokes_refresh_token(client):
    first = await register(client)
    rt1 = first.cookies[REFRESH_COOKIE]

    assert (await client.post("/api/v1/auth/logout")).status_code == 204

    _use_refresh_cookie(client, rt1)
    assert (await client.post("/api/v1/auth/refresh")).status_code == 401


async def test_workspace_context_header(client):
    token = (await register(client)).json()["access_token"]

    personal = await client.get("/api/v1/workspaces/current", headers=_auth(token))
    assert personal.status_code == 200
    assert personal.json()["type"] == "personal"

    explicit = await client.get(
        "/api/v1/workspaces/current",
        headers={**_auth(token), "X-Workspace-Id": personal.json()["id"]},
    )
    assert explicit.status_code == 200

    other = await client.get(
        "/api/v1/workspaces/current",
        headers={**_auth(token), "X-Workspace-Id": str(uuid.uuid4())},
    )
    assert other.status_code == 404


async def test_user_cannot_access_other_users_workspace(client):
    token_ana = (await register(client, email="ana@porquinho.com.br")).json()["access_token"]
    client.cookies.clear()
    token_bia = (await register(client, email="bia@porquinho.com.br")).json()["access_token"]

    ws_ana = (await client.get("/api/v1/workspaces/current", headers=_auth(token_ana))).json()["id"]
    resp = await client.get(
        "/api/v1/workspaces/current", headers={**_auth(token_bia), "X-Workspace-Id": ws_ana}
    )
    assert resp.status_code == 404
