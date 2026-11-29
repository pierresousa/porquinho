"""Notificações no celular/navegador (Web Push).

``notify`` é o ponto único: manda para todos os aparelhos inscritos de uma pessoa e apaga
inscrições que o navegador já descartou (404/410). Nunca levanta erro para quem chamou.
"""

import json
import logging
import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.crypto.http import new_client
from app.modules.push import webpush
from app.modules.push.models import AppSecret, PushSubscription

logger = logging.getLogger("porquinho.push")
outbox: list[dict] = []  # usado nos testes
VAPID_KEY = "vapid_private_pem"


async def _private_key(session: AsyncSession) -> str:
    row = await session.get(AppSecret, VAPID_KEY)
    if row is None:
        pem, _ = webpush.new_vapid_keys()
        row = AppSecret(key=VAPID_KEY, value=pem)
        session.add(row)
        await session.flush()
    return row.value


async def public_key(session: AsyncSession) -> str:
    return webpush.public_key_b64(await _private_key(session))


async def subscribe(session: AsyncSession, user_id: uuid.UUID, endpoint: str, p256dh: str, auth: str,
                    user_agent: str | None) -> None:
    existing = await session.scalar(select(PushSubscription).where(PushSubscription.endpoint == endpoint))
    if existing is None:
        session.add(PushSubscription(user_id=user_id, endpoint=endpoint, p256dh=p256dh, auth=auth,
                                     user_agent=(user_agent or "")[:300] or None))
    else:
        existing.user_id, existing.p256dh, existing.auth = user_id, p256dh, auth
    await session.flush()


async def unsubscribe(session: AsyncSession, user_id: uuid.UUID, endpoint: str) -> None:
    await session.execute(
        delete(PushSubscription).where(PushSubscription.user_id == user_id, PushSubscription.endpoint == endpoint)
    )


async def has_devices(session: AsyncSession, user_id: uuid.UUID) -> bool:
    return bool(await session.scalar(select(PushSubscription.id).where(PushSubscription.user_id == user_id).limit(1)))


async def notify(session: AsyncSession, user_id: uuid.UUID, title: str, body: str, url: str = "/dashboard",
                 tag: str | None = None) -> int:
    """Manda para todos os aparelhos da pessoa. Devolve quantos aceitaram."""
    subs = list(await session.scalars(select(PushSubscription).where(PushSubscription.user_id == user_id)))
    if not subs:
        return 0
    payload = json.dumps({"title": title, "body": body, "url": url, "tag": tag}).encode()
    settings = get_settings()
    if settings.environment == "test":
        outbox.extend({"user_id": user_id, "title": title, "body": body, "url": url} for _ in subs)
        return len(subs)
    pem = await _private_key(session)
    subject = f"mailto:{settings.email_from}" if settings.email_from else settings.app_url
    delivered = 0
    try:
        async with new_client() as client:
            for sub in subs:
                try:
                    resp = await client.post(
                        sub.endpoint,
                        content=webpush.encrypt(payload, sub.p256dh, sub.auth),
                        headers={
                            "Authorization": webpush.vapid_header(sub.endpoint, pem, subject),
                            "Content-Encoding": "aes128gcm",
                            "Content-Type": "application/octet-stream",
                            "TTL": "86400",
                            "Urgency": "normal",
                        },
                    )
                except Exception as exc:  # noqa: BLE001 - notificação nunca derruba a ação principal
                    logger.warning("Push falhou: %s", type(exc).__name__)
                    continue
                if resp.status_code in (404, 410):
                    await session.delete(sub)
                elif resp.status_code < 300:
                    delivered += 1
                else:
                    logger.warning("Push recusado: %s", resp.status_code)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Push indisponível: %s", type(exc).__name__)
    return delivered
