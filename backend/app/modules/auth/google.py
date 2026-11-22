"""Login com Google (OAuth 2.0 + OpenID Connect, fluxo "authorization code" com PKCE).

O estado e o verificador PKCE ficam num cookie httpOnly assinado (10 min). O callback
passa pelo próprio domínio do app (rewrite /api do Next), então o cookie de sessão
continua sendo "first-party".
"""

import base64
import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import httpx
import jwt

from app.core.config import get_settings
from app.modules.crypto.http import new_client

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
TOKENINFO_URL = "https://oauth2.googleapis.com/tokeninfo"
STATE_COOKIE = "porquinho_oauth"
STATE_COOKIE_PATH = "/api/v1/auth/google"
ISSUERS = {"accounts.google.com", "https://accounts.google.com"}


class GoogleError(Exception):
    pass


@dataclass(frozen=True)
class GoogleIdentity:
    sub: str
    email: str
    name: str
    email_verified: bool


def enabled() -> bool:
    s = get_settings()
    return bool(s.google_client_id and s.google_client_secret)


def redirect_uri() -> str:
    return f"{get_settings().app_url}/api/v1/auth/google/callback"


def safe_next(value: str | None) -> str:
    if not value or not value.startswith("/") or value.startswith("//") or "\\" in value:
        return "/dashboard"
    return value[:200]


def start(next_path: str | None) -> tuple[str, str]:
    """Devolve (URL do Google, valor do cookie de estado)."""
    settings = get_settings()
    state = secrets.token_urlsafe(24)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    cookie = jwt.encode(
        {"s": state, "v": verifier, "n": safe_next(next_path), "exp": datetime.now(UTC) + timedelta(minutes=10)},
        settings.jwt_secret,
        algorithm="HS256",
    )
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": redirect_uri(),
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "prompt": "select_account",
    }
    return f"{AUTH_URL}?{urlencode(params)}", cookie


def read_state(cookie: str | None, state: str | None) -> tuple[str, str]:
    """Confere o estado e devolve (verificador PKCE, próxima página)."""
    if not cookie or not state:
        raise GoogleError("Sessão de login expirada. Tente de novo.")
    try:
        data = jwt.decode(cookie, get_settings().jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise GoogleError("Sessão de login expirada. Tente de novo.") from None
    if not secrets.compare_digest(data.get("s", ""), state):
        raise GoogleError("Falha de segurança no login (estado inválido).")
    return data["v"], safe_next(data.get("n"))


async def exchange(code: str, verifier: str) -> GoogleIdentity:
    settings = get_settings()
    try:
        async with new_client() as client:
            resp = await client.post(
                TOKEN_URL,
                data={
                    "code": code,
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret,
                    "redirect_uri": redirect_uri(),
                    "grant_type": "authorization_code",
                    "code_verifier": verifier,
                },
            )
            if resp.status_code != 200:
                raise GoogleError("O Google recusou o login.")
            id_token = resp.json().get("id_token")
            if not id_token:
                raise GoogleError("O Google não devolveu a identidade.")
            # O endpoint tokeninfo do Google valida a assinatura e a validade do token.
            info_resp = await client.get(TOKENINFO_URL, params={"id_token": id_token})
    except httpx.HTTPError:
        raise GoogleError("Não foi possível falar com o Google.") from None
    if info_resp.status_code != 200:
        raise GoogleError("Identidade do Google inválida.")
    info = info_resp.json()
    if info.get("aud") != settings.google_client_id or info.get("iss") not in ISSUERS:
        raise GoogleError("Identidade do Google inválida.")
    if int(info.get("exp", 0)) < int(datetime.now(UTC).timestamp()):
        raise GoogleError("Login do Google expirado.")
    if not info.get("sub") or not info.get("email"):
        raise GoogleError("O Google não informou o e-mail.")
    return GoogleIdentity(
        sub=str(info["sub"]),
        email=str(info["email"]),
        name=str(info.get("name") or ""),
        email_verified=str(info.get("email_verified")).lower() == "true",
    )
