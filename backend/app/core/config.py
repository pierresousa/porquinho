from functools import lru_cache
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_SSL_MODES = {"allow", "prefer", "require", "verify-ca", "verify-full"}
_SYNC_SCHEMES = {"postgres", "postgresql", "postgresql+psycopg", "postgresql+psycopg2"}


def to_asyncpg_url(raw: str) -> tuple[str, dict[str, object]]:
    """Converte URLs do Neon/Supabase/Render para o driver asyncpg.

    - ``postgres://`` / ``postgresql://`` viram ``postgresql+asyncpg://``;
    - o asyncpg não aceita ``sslmode``/``channel_binding`` na query string,
      então o modo SSL é movido para ``connect_args``.
    """
    parts = urlsplit(raw.strip())
    scheme = "postgresql+asyncpg" if parts.scheme in _SYNC_SCHEMES else parts.scheme

    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    sslmode = query.pop("sslmode", None)
    ssl = query.pop("ssl", None)
    query.pop("channel_binding", None)

    connect_args: dict[str, object] = {}
    mode = sslmode or ssl
    if mode in _SSL_MODES:
        connect_args["ssl"] = mode

    url = urlunsplit((scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))
    return url, connect_args


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: Literal["development", "test", "production"] = "development"
    database_url: str = "postgresql+asyncpg://porquinho:porquinho@localhost:5432/porquinho"

    jwt_secret: str = "dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 30
    # Janela em que um refresh token recém-rotacionado ainda é tolerado
    # (duas abas renovando ao mesmo tempo) sem disparar a detecção de reuso.
    refresh_reuse_grace_seconds: int = 30

    cors_origins: str = "http://localhost:3000"
    cookie_secure: bool = False

    # ---- Cripto (Fase 9). Todos opcionais: sem chave, a rede aparece como indisponível.
    etherscan_api_key: str | None = None  # Ethereum, Arbitrum, Polygon (plano grátis)
    routescan_api_key: str | None = None  # Base (funciona sem chave no plano grátis)
    coingecko_api_key: str | None = None  # opcional (Demo key) — cotação atual
    brapi_token: str | None = None
    # Login com Google (opcional). Callback: {public_app_url}/api/v1/auth/google/callback
    google_client_id: str | None = None
    google_client_secret: str | None = None
    # Endereço público do app (frontend). Usado nos links de e-mail e no retorno do Google.
    public_app_url: str | None = None  # padrão: a primeira origem de CORS_ORIGINS
    # E-mail transacional (recuperação de senha) via API HTTP da Brevo — o Render grátis bloqueia SMTP.
    brevo_api_key: str | None = None
    email_from: str | None = None
    email_from_name: str = "Porquinho"
    # Segredo do agendamento diário de lembretes (POST /internal/reminders/run). Sem ele, desligado.
    cron_secret: str | None = None
    # Monitoramento de erros (opcional): DSN do Sentry.
    # Open Finance (Meu Pluggy): chave AES-256 (32 bytes em base64) que cifra as credenciais de cada
    # pessoa no banco. Sem ela, a integração fica desligada. Nunca coloque no código nem no banco.
    openfinance_key: str | None = None
    sentry_dsn: str | None = None  # opcional: cotações da B3 pela brapi.dev (reserva se o Yahoo falhar)

    @model_validator(mode="after")
    def _check_production(self) -> "Settings":
        if self.environment == "production":
            if self.jwt_secret.startswith("dev-") or len(self.jwt_secret) < 32:
                raise ValueError("JWT_SECRET precisa ter ao menos 32 caracteres aleatórios em produção.")
            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE deve ser true em produção.")
        return self

    @property
    def app_url(self) -> str:
        url = self.public_app_url or (self.cors_origin_list or ["http://localhost:3000"])[0]
        return url.rstrip("/")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def async_database(self) -> tuple[str, dict[str, object]]:
        return to_asyncpg_url(self.database_url)


@lru_cache
def get_settings() -> Settings:
    return Settings()
