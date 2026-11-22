"""Cliente HTTP compartilhado (substituível nos testes)."""

from collections.abc import Callable

import httpx

USER_AGENT = "Porquinho/0.9 (+https://github.com/pierresousa/porquinho)"


def _default_factory() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=httpx.Timeout(20.0), headers={"User-Agent": USER_AGENT})


client_factory: Callable[[], httpx.AsyncClient] = _default_factory


def new_client() -> httpx.AsyncClient:
    return client_factory()


class ProviderError(Exception):
    """Falha de uma fonte externa. A mensagem vai para o usuário."""
