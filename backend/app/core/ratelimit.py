"""Limite de tentativas em memória (uma instância no Render free basta).

- Por IP: limita o volume de chamadas a login/cadastro/renovação de sessão.
- Por e-mail: após 5 senhas erradas em 15 minutos, bloqueia novas tentativas
  daquele e-mail até a janela passar (protege contra adivinhação de senha).
"""

import math
import os
import time
from collections import deque

from fastapi import Request

from app.shared.errors import TooManyRequests


class SlidingWindow:
    def __init__(self) -> None:
        self._events: dict[str, deque[float]] = {}

    def _prune(self, key: str, window: float, now: float) -> deque[float]:
        events = self._events.setdefault(key, deque())
        while events and now - events[0] >= window:
            events.popleft()
        return events

    def retry_after(self, key: str, limit: int, window: float) -> float | None:
        now = time.monotonic()
        events = self._prune(key, window, now)
        if len(events) >= limit:
            return window - (now - events[0])
        return None

    def add(self, key: str) -> None:
        self._events.setdefault(key, deque()).append(time.monotonic())

    def hit(self, key: str, limit: int, window: float) -> float | None:
        wait = self.retry_after(key, limit, window)
        if wait is None:
            self.add(key)
        return wait

    def reset(self, key: str | None = None) -> None:
        if key is None:
            self._events.clear()
        else:
            self._events.pop(key, None)


limiter = SlidingWindow()

# Os testes de ponta a ponta abrem dezenas de telas por minuto do mesmo IP: lá o limite é multiplicado.
_SCALE = max(1, int(os.environ.get("RATE_LIMIT_SCALE", "1") or 1))
IP_LIMIT, IP_WINDOW = 20 * _SCALE, 60.0
IP_LIMITS = {k: v * _SCALE for k, v in
             {"refresh": 60, "forgot": 5, "reset": 10, "google": 20, "client-error": 30, "ask-feedback": 10}.items()}  # refresh: a cada página aberta
LOGIN_FAILURES, LOGIN_WINDOW = 5, 15 * 60.0


def client_ip(request: Request) -> str:
    """IP do usuário. Atrás da Vercel + Render, vem no primeiro item do X-Forwarded-For.
    (Pode ser forjado; por isso o bloqueio principal é por e-mail, não por IP.)"""
    forwarded = request.headers.get("x-forwarded-for", "")
    first = forwarded.split(",")[0].strip()
    if first:
        return first
    return request.client.host if request.client else "desconhecido"


def _too_many(wait: float) -> TooManyRequests:
    minutes = max(1, math.ceil(wait / 60))
    return TooManyRequests(
        f"Muitas tentativas. Tente de novo em {minutes} minuto{'s' if minutes > 1 else ''}.",
        retry_after=math.ceil(wait),
    )


def limit_by_ip(group: str):
    async def dependency(request: Request) -> None:
        wait = limiter.hit(f"ip:{group}:{client_ip(request)}", IP_LIMITS.get(group, IP_LIMIT), IP_WINDOW)
        if wait is not None:
            raise _too_many(wait)

    return dependency


def check_login_allowed(email: str) -> None:
    wait = limiter.retry_after(f"login:{email}", LOGIN_FAILURES, LOGIN_WINDOW)
    if wait is not None:
        raise _too_many(wait)


def record_login_failure(email: str) -> None:
    limiter.add(f"login:{email}")


def clear_login_failures(email: str) -> None:
    limiter.reset(f"login:{email}")
