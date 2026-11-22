"""Envio de e-mail transacional pela API HTTP da Brevo (o Render grátis bloqueia SMTP).

Sem BREVO_API_KEY: em desenvolvimento o e-mail vai para o log; nos testes, para ``outbox``.
"""

import logging

import httpx

from app.core.config import get_settings
from app.modules.crypto.http import new_client

logger = logging.getLogger("porquinho.mail")
outbox: list[dict] = []  # usado nos testes


def configured() -> bool:
    s = get_settings()
    return bool(s.brevo_api_key and s.email_from)


async def send(to: str, name: str, subject: str, text: str, html: str) -> bool:
    settings = get_settings()
    message = {"to": to, "subject": subject, "text": text}
    if settings.environment == "test":
        outbox.append(message)
        return True
    if not configured():
        if settings.environment == "production":
            logger.warning("E-mail não configurado (BREVO_API_KEY/EMAIL_FROM): mensagem não enviada.")
        else:
            logger.info("E-mail (simulado) para %s: %s\n%s", to, subject, text)
        return False
    try:
        async with new_client() as client:
            resp = await client.post(
                "https://api.brevo.com/v3/smtp/email",
                headers={"api-key": settings.brevo_api_key, "accept": "application/json"},
                json={
                    "sender": {"name": settings.email_from_name, "email": settings.email_from},
                    "to": [{"email": to, "name": name}],
                    "subject": subject,
                    "textContent": text,
                    "htmlContent": html,
                },
            )
        if resp.status_code >= 300:
            logger.error("Brevo respondeu %s ao enviar e-mail.", resp.status_code)
            return False
        return True
    except httpx.HTTPError as exc:
        logger.error("Falha ao enviar e-mail: %s", type(exc).__name__)
        return False
