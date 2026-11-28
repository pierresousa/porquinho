"""ID por requisição, log de acesso enxuto e cabeçalhos de segurança.

Middleware ASGI puro (não usa BaseHTTPMiddleware) para não interferir no
upload de extratos, que lê o corpo da requisição em streaming.
"""

import logging
import re
import time
import uuid

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("porquinho.access")
SLOW_MS = 1500  # requisições mais lentas que isso aparecem como aviso no log
_SAFE_ID = re.compile(r"^[A-Za-z0-9_-]{6,64}$")


def configure_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming = dict(scope.get("headers") or []).get(b"x-request-id", b"").decode("latin-1")
        request_id = incoming if _SAFE_ID.match(incoming) else uuid.uuid4().hex[:12]
        scope.setdefault("state", {})["request_id"] = request_id
        path = scope.get("path", "")
        status = 500
        started = time.perf_counter()

        async def send_wrapper(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                headers["Referrer-Policy"] = "no-referrer"
                if path.startswith("/api/v1") and "cache-control" not in headers:
                    headers["Cache-Control"] = "no-store"  # dados financeiros não ficam em cache
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            elapsed = (time.perf_counter() - started) * 1000
            # Só método, caminho e status — nunca corpo, query string ou cabeçalhos.
            level = logging.WARNING if elapsed > SLOW_MS or status >= 500 else logging.INFO
            logger.log(level, "%s %s %s %.0fms rid=%s", scope.get("method"), safe_path(path), status, elapsed, request_id)


_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)
_SECRETISH = re.compile(r"^[A-Za-z0-9_\-]{32,}$")


def safe_path(path: str) -> str:
    """Esconde tokens de convite e afins que vêm no caminho (ex.: /split-invites/<token>)."""
    return "/".join(
        "***" if _SECRETISH.match(part) and not _UUID.match(part) else part for part in path.split("/")
    )


def init_sentry(dsn: str | None, environment: str) -> bool:
    """Liga o Sentry (opcional). Não envia dados pessoais nem corpo das requisições."""
    if not dsn:
        return False
    try:
        import sentry_sdk
    except ImportError:  # pragma: no cover
        logging.getLogger("porquinho").warning("sentry-sdk não instalado; monitoramento desligado.")
        return False

    def scrub(event, _hint):
        request = event.get("request") or {}
        for key in ("cookies", "data", "headers", "query_string"):
            request.pop(key, None)
        event.pop("user", None)
        return event

    sentry_sdk.init(dsn=dsn, environment=environment, send_default_pii=False, traces_sample_rate=0.0,
                    before_send=scrub)
    return True


def capture_message(message: str) -> None:
    try:
        import sentry_sdk

        if sentry_sdk.is_initialized():
            sentry_sdk.capture_message(message, level="error")
    except ImportError:  # pragma: no cover
        pass
