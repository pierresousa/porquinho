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
    brapi_token: str | None = None  # opcional: cotações da B3 pela brapi.dev (reserva se o Yahoo falhar)

    @model_validator(mode="after")
    def _check_production(self) -> "Settings":
        if self.environment == "production":
            if self.jwt_secret.startswith("dev-") or len(self.jwt_secret) < 32:
                raise ValueError("JWT_SECRET precisa ter ao menos 32 caracteres aleatórios em produção.")
            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE deve ser true em produção.")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def async_database(self) -> tuple[str, dict[str, object]]:
        return to_asyncpg_url(self.database_url)


@lru_cache
def get_settings() -> Settings:
    return Settings()
