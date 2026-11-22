from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from app.core import mailer
from app.core.config import get_settings
from app.modules.auth.google import STATE_COOKIE
from app.modules.crypto import http as crypto_http
from tests.conftest import register

API = "/api/v1"
EMAIL = "ana@porquinho.com.br"


@pytest.fixture(autouse=True)
def clean_outbox():
    mailer.outbox.clear()
    yield
    mailer.outbox.clear()


def _token_from_mail() -> str:
    text = mailer.outbox[-1]["text"]
    link = next(word for word in text.split() if "redefinir-senha?token=" in word)
    return parse_qs(urlparse(link).query)["token"][0]


async def test_forgot_and_reset_password(client):
    await register(client)
    unknown = await client.post(f"{API}/auth/forgot-password", json={"email": "ninguem@porquinho.com.br"})
    known = await client.post(f"{API}/auth/forgot-password", json={"email": EMAIL.upper()})
    assert unknown.status_code == known.status_code == 200
    assert unknown.json() == known.json()  # não revela se o e-mail existe
    assert len(mailer.outbox) == 1 and mailer.outbox[0]["to"] == EMAIL
    token = _token_from_mail()

    weak = await client.post(f"{API}/auth/reset-password", json={"token": token, "new_password": "123"})
    assert weak.status_code == 422
    ok = await client.post(f"{API}/auth/reset-password", json={"token": token, "new_password": "nova-senha-789"})
    assert ok.status_code == 200 and ok.json()["user"]["email"] == EMAIL
    again = await client.post(f"{API}/auth/reset-password", json={"token": token, "new_password": "outra-senha-000"})
    assert again.status_code == 400  # o link só funciona uma vez

    login = await client.post(f"{API}/auth/login", json={"email": EMAIL, "password": "nova-senha-789"})
    assert login.status_code == 200
    old = await client.post(f"{API}/auth/login", json={"email": EMAIL, "password": "senha-forte-123"})
    assert old.status_code == 401


async def test_reset_links_are_limited_per_email(client):
    await register(client)
    for _ in range(5):
        await client.post(f"{API}/auth/forgot-password", json={"email": EMAIL})
    assert len(mailer.outbox) == 3


async def test_providers(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "google_client_id", None)
    first = (await client.get(f"{API}/auth/providers")).json()
    assert first["google"] is False and first["password_reset_email"] is False
    assert first["app_url"].startswith("http")
    monkeypatch.setattr(get_settings(), "google_client_id", "id")
    monkeypatch.setattr(get_settings(), "google_client_secret", "segredo")
    monkeypatch.setattr(get_settings(), "brevo_api_key", "chave")
    monkeypatch.setattr(get_settings(), "email_from", "porquinho@exemplo.com")
    second = (await client.get(f"{API}/auth/providers")).json()
    assert second["google"] is True and second["password_reset_email"] is True


def google_handler(identity: dict):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "oauth2.googleapis.com" and request.url.path == "/token":
            body = parse_qs(request.content.decode())
            assert body["code_verifier"][0] and body["client_secret"] == ["segredo"]
            return httpx.Response(200, json={"id_token": "token-falso", "access_token": "x"})
        if request.url.host == "oauth2.googleapis.com" and request.url.path == "/tokeninfo":
            return httpx.Response(200, json=identity)
        return httpx.Response(404)

    return handler


async def _google_login(client, monkeypatch, identity: dict, next_path="/relatorios"):
    settings = get_settings()
    monkeypatch.setattr(settings, "google_client_id", "id-do-app")
    monkeypatch.setattr(settings, "google_client_secret", "segredo")
    monkeypatch.setattr(settings, "public_app_url", "https://app.porquinho.test")
    monkeypatch.setattr(crypto_http, "client_factory",
                        lambda: httpx.AsyncClient(transport=httpx.MockTransport(google_handler(identity))))
    start = await client.get(f"{API}/auth/google/start", params={"next": next_path})
    assert start.status_code == 302
    url = urlparse(start.headers["location"])
    params = parse_qs(url.query)
    assert url.netloc == "accounts.google.com" and params["code_challenge_method"] == ["S256"]
    assert params["redirect_uri"] == ["https://app.porquinho.test/api/v1/auth/google/callback"]
    return await client.get(f"{API}/auth/google/callback", params={"code": "abc", "state": params["state"][0]})


IDENTITY = {"aud": "id-do-app", "iss": "https://accounts.google.com", "exp": "9999999999", "sub": "google-123",
            "email": "bia@gmail.com", "email_verified": "true", "name": "Bia Lima"}


async def test_google_creates_account_and_can_set_password(client, monkeypatch):
    resp = await _google_login(client, monkeypatch, IDENTITY)
    assert resp.status_code == 302 and resp.headers["location"] == "https://app.porquinho.test/relatorios"
    session = await client.post(f"{API}/auth/refresh")
    assert session.status_code == 200
    user = session.json()["user"]
    assert user["email"] == "bia@gmail.com" and user["has_password"] is False
    headers = {"Authorization": f"Bearer {session.json()['access_token']}"}
    assert len((await client.get(f"{API}/auth/me", headers=headers)).json()["workspaces"]) == 1

    # Sem senha ainda: login por senha falha, mas dá para definir uma sem a "senha atual".
    assert (await client.post(f"{API}/auth/login", json={"email": "bia@gmail.com", "password": "x"})).status_code == 401
    defined = await client.post(f"{API}/auth/change-password", json={"new_password": "senha-da-bia-1"}, headers=headers)
    assert defined.status_code == 200 and defined.json()["user"]["has_password"] is True
    login = await client.post(f"{API}/auth/login", json={"email": "bia@gmail.com", "password": "senha-da-bia-1"})
    assert login.status_code == 200


async def test_google_links_existing_account_and_rejects_bad_tokens(client, monkeypatch):
    await register(client)
    resp = await _google_login(client, monkeypatch, {**IDENTITY, "email": EMAIL, "sub": "google-ana"})
    assert resp.status_code == 302
    me = (await client.post(f"{API}/auth/refresh")).json()["user"]
    assert me["email"] == EMAIL and me["has_password"] is True

    client.cookies.clear()
    wrong_aud = await _google_login(client, monkeypatch, {**IDENTITY, "aud": "outro-app"})
    assert wrong_aud.headers["location"].endswith("/login?erro=google")
    unverified = await _google_login(client, monkeypatch, {**IDENTITY, "sub": "novo", "email_verified": "false"})
    assert unverified.headers["location"].endswith("/login?erro=google")

    # Estado adulterado (CSRF) é recusado.
    client.cookies.set(STATE_COOKIE, "lixo", domain="api.porquinho.test", path="/api/v1/auth/google")
    forged = await client.get(f"{API}/auth/google/callback", params={"code": "abc", "state": "x"})
    assert forged.headers["location"].endswith("/login?erro=google")


async def test_google_disabled_and_client_errors(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "google_client_id", None)
    resp = await client.get(f"{API}/auth/google/start")
    assert resp.status_code == 302 and "google-desativado" in resp.headers["location"]
    reported = await client.post(f"{API}/client-errors", json={"message": "TypeError: x is undefined", "path": "/dashboard"})
    assert reported.status_code == 204
