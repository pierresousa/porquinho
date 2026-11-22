import httpx
import pytest_asyncio

from app.main import app
from app.modules.dashboard import service as dashboard_service
from app.modules.auth.router import REFRESH_COOKIE, REFRESH_COOKIE_PATH
from tests.conftest import BASE_URL, register

API = "/api/v1"
EMAIL = "ana@porquinho.com.br"


async def _login(client, password, email=EMAIL):
    return await client.post(f"{API}/auth/login", json={"email": email, "password": password})


async def test_login_lockout_after_five_failures(client):
    await register(client)
    for _ in range(5):
        assert (await _login(client, "senha-errada")).status_code == 401
    blocked = await _login(client, "senha-forte-123")  # até a senha certa espera
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) > 0
    assert "Muitas tentativas" in blocked.json()["detail"]
    # Outro e-mail não é afetado.
    assert (await _login(client, "x", email="outra@porquinho.com.br")).status_code == 401


async def test_success_resets_failures(client):
    await register(client)
    for _ in range(4):
        await _login(client, "senha-errada")
    assert (await _login(client, "senha-forte-123")).status_code == 200
    for _ in range(4):
        assert (await _login(client, "senha-errada")).status_code == 401


async def test_ip_limit(client):
    statuses = [(await _login(client, "x", email=f"u{i}@porquinho.com.br")).status_code for i in range(21)]
    assert statuses[:20] == [401] * 20 and statuses[20] == 429


async def test_change_password_revokes_other_sessions(client):
    first = await register(client)
    old_refresh = first.cookies[REFRESH_COOKIE]
    headers = {"Authorization": f"Bearer {first.json()['access_token']}"}

    wrong = await client.post(f"{API}/auth/change-password",
                              json={"current_password": "errada", "new_password": "nova-senha-456"}, headers=headers)
    assert wrong.status_code == 400

    ok = await client.post(f"{API}/auth/change-password",
                           json={"current_password": "senha-forte-123", "new_password": "nova-senha-456"},
                           headers=headers)
    assert ok.status_code == 200
    assert (await _login(client, "senha-forte-123")).status_code == 401
    assert (await _login(client, "nova-senha-456")).status_code == 200

    client.cookies.clear()
    client.cookies.set(REFRESH_COOKIE, old_refresh, domain="api.porquinho.test", path=REFRESH_COOKIE_PATH)
    assert (await client.post(f"{API}/auth/refresh")).status_code == 401


async def test_security_headers_and_request_id(client, auth):
    resp = await client.get(f"{API}/auth/me", headers={**auth, "X-Request-ID": "teste-123456"})
    assert resp.headers["X-Request-ID"] == "teste-123456"
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["X-Frame-Options"] == "DENY"
    assert resp.headers["Cache-Control"] == "no-store"
    generated = await client.get(f"{API}/health")
    assert len(generated.headers["X-Request-ID"]) == 12
    assert (await client.get(f"{API}/health/db")).json() == {"status": "ok", "database": "ok"}


@pytest_asyncio.fixture
async def lenient_client():
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url=BASE_URL) as c:
        yield c


async def test_unexpected_error_returns_code(lenient_client, monkeypatch):
    token = (await register(lenient_client)).json()["access_token"]

    async def boom(*args, **kwargs):
        raise RuntimeError("falha simulada")

    monkeypatch.setattr(dashboard_service, "summary", boom)
    resp = await lenient_client.get(f"{API}/dashboard", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 500
    rid = resp.headers["X-Request-ID"]
    assert rid in resp.json()["detail"]
    assert "falha simulada" not in resp.text  # detalhes internos não vazam


async def test_exports(client, auth):
    acc = (await client.post(f"{API}/accounts", json={"name": "Nubank", "type": "checking"}, headers=auth)).json()["id"]
    await client.post(
        f"{API}/transactions",
        json={"account_id": acc, "date": "2026-11-05", "description": "Café; com ponto e vírgula",
              "amount": "-12.50", "kind": "expense"},
        headers=auth,
    )
    csv_resp = await client.get(f"{API}/export/transactions.csv", headers=auth)
    assert csv_resp.status_code == 200
    assert csv_resp.headers["content-type"].startswith("text/csv")
    assert "attachment" in csv_resp.headers["content-disposition"]
    text = csv_resp.content.decode("utf-8")
    assert text.startswith("﻿Data;Descrição;Valor")
    assert '05/11/2026;"Café; com ponto e vírgula";-12,50;Despesa;;Nubank' in text

    backup = (await client.get(f"{API}/export/backup.json", headers=auth)).json()
    assert backup["format"] == "porquinho-backup"
    assert backup["transactions"][0]["amount"] == "-12.50"
    assert backup["accounts"][0]["name"] == "Nubank"
