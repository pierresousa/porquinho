"""Cliente mínimo da API do Pluggy (só leitura + token do widget).

As credenciais chegam aqui já abertas, vivem só durante a requisição e nunca são registradas
em log: as mensagens de erro são nossas, sem repetir o que o Pluggy devolveu no corpo.
"""

from collections.abc import Callable
from typing import Any

import httpx

BASE_URL = "https://api.pluggy.ai"
USER_AGENT = "Porquinho/1.0 (+https://porquinho-finance.vercel.app)"
MAX_PAGES = 40  # 40 × 500 lançamentos por conta em uma sincronização é mais que suficiente


def _default_factory() -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url=BASE_URL, timeout=httpx.Timeout(30.0), headers={"User-Agent": USER_AGENT})


client_factory: Callable[[], httpx.AsyncClient] = _default_factory


class PluggyError(Exception):
    """Falha ao falar com o Pluggy. ``code`` ajuda a tela a explicar o que fazer."""

    def __init__(self, message: str, code: str = "error") -> None:
        super().__init__(message)
        self.code = code


def _code(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return ""
    return str(body.get("codeDescription") or body.get("code") or "") if isinstance(body, dict) else ""


def _raise_for(response: httpx.Response, what: str) -> None:
    if response.is_success:
        return
    code = _code(response)
    if response.status_code == 401 and "EXPIRED" in code.upper():
        raise PluggyError("Seu Client Secret do Pluggy venceu. Gere um novo no painel do Pluggy e salve aqui.",
                          "expired")
    if response.status_code in (401, 403) and what == "auth":
        raise PluggyError("Client ID ou Client Secret incorretos.", "invalid")
    if response.status_code == 404:
        raise PluggyError(f"{what} não encontrado no Pluggy.", "not_found")
    if response.status_code == 429:
        raise PluggyError("O Pluggy pediu para esperar um pouco. Tente de novo em alguns minutos.", "rate_limited")
    if response.status_code >= 500:
        raise PluggyError("O Pluggy está fora do ar agora. Tente de novo mais tarde.", "unavailable")
    raise PluggyError(f"O Pluggy recusou o pedido ({response.status_code}).", "error")


class Pluggy:
    """Uma sessão com a API: autentica uma vez e reaproveita a API key (vale 2 horas)."""

    def __init__(self, client_id: str, client_secret: str) -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._http: httpx.AsyncClient | None = None
        self._api_key: str | None = None

    async def __aenter__(self) -> "Pluggy":
        self._http = client_factory()
        return self

    async def __aexit__(self, *exc: object) -> None:
        if self._http is not None:
            await self._http.aclose()
        self._client_secret = ""
        self._api_key = None

    async def _request(self, method: str, path: str, what: str, **kwargs: Any) -> Any:
        assert self._http is not None
        try:
            response = await self._http.request(method, path, **kwargs)
        except httpx.HTTPError:
            raise PluggyError("Não foi possível falar com o Pluggy agora. Tente de novo mais tarde.",
                              "unavailable") from None
        _raise_for(response, what)
        try:
            return response.json()
        except ValueError:
            raise PluggyError("Resposta inesperada do Pluggy.", "error") from None

    async def authenticate(self) -> None:
        body = {"clientId": self._client_id, "clientSecret": self._client_secret}
        data = await self._request("POST", "/auth", "auth", json=body)
        key = data.get("apiKey") if isinstance(data, dict) else None
        if not key:
            raise PluggyError("Resposta inesperada do Pluggy.", "error")
        self._api_key = key

    async def _get(self, path: str, what: str, params: dict[str, str] | None = None) -> Any:
        if self._api_key is None:
            await self.authenticate()
        return await self._request("GET", path, what, params=params, headers={"X-API-KEY": self._api_key or ""})

    async def connect_token(self, client_user_id: str, item_id: str | None = None) -> str:
        if self._api_key is None:
            await self.authenticate()
        # Sem avoidDuplicates: no Meu Pluggy não há como listar as conexões pela API, então barrar uma
        # conexão repetida deixaria a pessoa sem saída. Uma conexão a mais não duplica lançamentos aqui.
        body: dict[str, Any] = {"options": {"clientUserId": client_user_id}}
        if item_id:
            body["itemId"] = item_id
        data = await self._request("POST", "/connect_token", "token", json=body,
                                   headers={"X-API-KEY": self._api_key or ""})
        token = data.get("accessToken") if isinstance(data, dict) else None
        if not token:
            raise PluggyError("Resposta inesperada do Pluggy.", "error")
        return token

    async def item(self, item_id: str) -> dict[str, Any]:
        return await self._get(f"/items/{item_id}", "Conexão")

    async def accounts(self, item_id: str) -> list[dict[str, Any]]:
        data = await self._get("/accounts", "Conexão", {"itemId": item_id})
        return list(data.get("results") or []) if isinstance(data, dict) else []

    async def transactions(self, account_id: str, date_from: str, date_to: str) -> list[dict[str, Any]]:
        """Lançamentos de uma conta entre duas datas (yyyy-mm-dd), seguindo o cursor."""
        params: dict[str, str] = {"accountId": account_id, "dateFrom": date_from, "dateTo": date_to}
        out: list[dict[str, Any]] = []
        for _ in range(MAX_PAGES):
            data = await self._get("/v2/transactions", "Conta", params)
            if not isinstance(data, dict):
                break
            out.extend(data.get("results") or [])
            nxt = data.get("next")
            if not nxt:
                break
            after = httpx.QueryParams(str(nxt).lstrip("?")).get("after")
            if not after:
                break
            params = {"accountId": account_id, "dateFrom": date_from, "dateTo": date_to, "after": after}
        return out
