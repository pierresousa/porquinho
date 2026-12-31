"""Open Finance pelo Meu Pluggy, com a API do Pluggy simulada (nenhuma chamada real)."""

import base64
import datetime as dt
import json
import os
import uuid

import httpx
import pytest
from sqlalchemy import select

from app.core.db import SessionLocal
from app.modules.openfinance import client as pluggy_client
from app.modules.openfinance import convert, vault
from app.modules.openfinance.models import PluggyConnection

CLIENT_ID = "11111111-2222-3333-4444-555555556789"
SECRET = "pluggy_sk_segredo-de-teste-0123456789"
ITEM = "aaaaaaaa-0000-0000-0000-000000000001"
TODAY = convert.today_brt()
DAY = TODAY.isoformat() + "T00:00:00.000Z"


class FakePluggy:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.secret_ok = True
        self.expired = False
        self.consent = "2099-12-01T00:00:00.000Z"
        self.bank_txs = [
            {"id": "t1", "date": DAY, "amount": 2500, "type": "CREDIT", "status": "POSTED",
             "description": "SALARIO EMPRESA X"},
            {"id": "t2", "date": DAY, "amount": 42.9, "type": "DEBIT", "status": "POSTED",
             "description": "IFOOD *RESTAURANTE"},
            {"id": "t3", "date": DAY, "amount": 10, "type": "DEBIT", "status": "PENDING",
             "description": "PENDENTE"},
        ]
        self.card_txs = [
            {"id": "c1", "date": DAY, "amount": 300, "type": "DEBIT", "status": "POSTED",
             "description": "LOJA PARCELADA", "creditCardMetadata": {"installmentNumber": 1, "totalInstallments": 3}},
        ]

    def handler(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        self.calls.append(f"{request.method} {path}")
        if path == "/auth":
            body = json.loads(request.content)
            if self.expired:
                return httpx.Response(401, json={"codeDescription": "CLIENT_SECRET_EXPIRED"})
            if not self.secret_ok or body["clientSecret"] != SECRET:
                return httpx.Response(401, json={"message": "unauthorized"})
            return httpx.Response(200, json={"apiKey": "api-key-temporaria"})
        assert request.headers.get("X-API-KEY") == "api-key-temporaria"
        if path == "/connect_token":
            return httpx.Response(200, json={"accessToken": "connect-token-123"})
        if path == f"/items/{ITEM}":
            return httpx.Response(200, json={"id": ITEM, "status": "UPDATED", "connector": {"name": "MeuPluggy"},
                                             "consentExpiresAt": self.consent})
        if path.startswith("/items/"):
            return httpx.Response(404, json={"message": "not found"})
        if path == "/accounts":
            return httpx.Response(200, json={"results": [
                {"id": "acc-bank", "type": "BANK", "subtype": "CHECKING_ACCOUNT", "name": "Conta Nubank",
                 "number": "0001/1234567-8", "balance": 1500.25},
                {"id": "acc-card", "type": "CREDIT", "subtype": "CREDIT_CARD", "name": "Nubank Ultravioleta",
                 "number": "9876", "balance": 300, "creditData": {"creditLimit": 8000}},
            ]})
        if path == "/v2/transactions":
            account = request.url.params["accountId"]
            data = self.bank_txs if account == "acc-bank" else self.card_txs
            return httpx.Response(200, json={"results": data, "next": None})
        return httpx.Response(404)


@pytest.fixture
def fake(monkeypatch):
    key = os.urandom(32)
    monkeypatch.setattr(vault, "_key", lambda: key)
    fake = FakePluggy()
    monkeypatch.setattr(pluggy_client, "client_factory",
                        lambda: httpx.AsyncClient(base_url="https://api.pluggy.ai",
                                                  transport=httpx.MockTransport(fake.handler)))
    return fake


async def _setup(client, auth):
    r = await client.put("/api/v1/openfinance/credentials", headers=auth,
                         json={"client_id": CLIENT_ID, "client_secret": SECRET})
    assert r.status_code == 200, r.text
    r = await client.post("/api/v1/openfinance/items", headers=auth, json={"item_id": ITEM})
    assert r.status_code == 200, r.text
    return r.json()


def test_key_from_settings(monkeypatch):
    from types import SimpleNamespace

    good = base64.urlsafe_b64encode(os.urandom(32)).decode().rstrip("=")
    monkeypatch.setattr(vault, "get_settings", lambda: SimpleNamespace(openfinance_key=good))
    assert vault.available()
    monkeypatch.setattr(vault, "get_settings", lambda: SimpleNamespace(openfinance_key="curta"))
    assert not vault.available()
    monkeypatch.setattr(vault, "get_settings", lambda: SimpleNamespace(openfinance_key=None))
    assert not vault.available()


async def test_disabled_without_server_key(client, auth, monkeypatch):
    def no_key() -> bytes:
        raise vault.VaultUnavailable("sem chave")

    monkeypatch.setattr(vault, "_key", no_key)
    r = await client.get("/api/v1/openfinance", headers=auth)
    assert r.json() == {"available": False, "connection": None}
    r = await client.put("/api/v1/openfinance/credentials", headers=auth,
                         json={"client_id": CLIENT_ID, "client_secret": SECRET})
    assert r.status_code == 422


async def test_credentials_validated_and_encrypted(client, auth, fake):
    fake.secret_ok = False
    r = await client.put("/api/v1/openfinance/credentials", headers=auth,
                         json={"client_id": CLIENT_ID, "client_secret": SECRET})
    assert r.status_code == 422
    assert "incorretos" in r.json()["detail"]

    fake.secret_ok = True
    r = await client.put("/api/v1/openfinance/credentials", headers=auth,
                         json={"client_id": CLIENT_ID, "client_secret": SECRET})
    assert r.status_code == 200
    body = r.text
    assert SECRET not in body and CLIENT_ID not in body
    assert r.json()["connection"]["client_id_hint"] == "6789"

    async with SessionLocal() as session:
        conn = await session.scalar(select(PluggyConnection))
        assert SECRET not in conn.credentials and CLIENT_ID not in conn.credentials
        assert conn.credentials.startswith("v1:")
        assert vault.open_(conn.id, conn.credentials) == (CLIENT_ID, SECRET)
        # Amarrado à conexão: o mesmo texto cifrado não abre em outra linha.
        with pytest.raises(vault.VaultError):
            vault.open_(uuid.uuid4(), conn.credentials)


async def test_connect_token_and_items(client, auth, fake):
    r = await client.post("/api/v1/openfinance/connect-token", headers=auth)
    assert r.status_code == 404  # sem credencial ainda

    data = await _setup(client, auth)
    conn = data["connection"]
    assert conn["items"][0]["connector_name"] == "MeuPluggy"
    names = {a["name"]: a for a in conn["accounts"]}
    assert names["Conta Nubank"]["type"] == "checking" and names["Conta Nubank"]["number_hint"] == "5678"
    assert names["Nubank Ultravioleta"]["type"] == "credit_card"

    r = await client.post("/api/v1/openfinance/connect-token", headers=auth)
    assert r.json() == {"access_token": "connect-token-123"}

    r = await client.post("/api/v1/openfinance/items", headers=auth,
                          json={"item_id": "bbbbbbbb-0000-0000-0000-000000000002"})
    assert r.status_code == 404


async def test_sync_imports_once_and_respects_mapping(client, auth, fake):
    data = await _setup(client, auth)
    links = {a["name"]: a["id"] for a in data["connection"]["accounts"]}

    r = await client.post("/api/v1/openfinance/sync", headers=auth)
    assert r.json()["imported"] == 0 and r.json()["pending_accounts"] == 2

    r = await client.put(f"/api/v1/openfinance/accounts/{links['Conta Nubank']}", headers=auth,
                         json={"create": True})
    assert r.status_code == 200
    bank = next(a for a in r.json()["connection"]["accounts"] if a["name"] == "Conta Nubank")["account"]
    r = await client.put(f"/api/v1/openfinance/accounts/{links['Nubank Ultravioleta']}", headers=auth,
                         json={"create": True})
    card = next(a for a in r.json()["connection"]["accounts"] if a["name"] == "Nubank Ultravioleta")["account"]

    r = await client.post("/api/v1/openfinance/sync?auto=true", headers=auth)
    assert r.status_code == 200, r.text
    assert r.json()["ran"] is True
    assert r.json()["imported"] == 3  # pendente fica de fora

    txs = (await client.get(f"/api/v1/transactions?account_id={bank['id']}", headers=auth)).json()
    items = txs["items"] if isinstance(txs, dict) else txs
    kinds = sorted(t["kind"] for t in items)
    assert kinds == ["expense", "income"]

    accounts = (await client.get("/api/v1/accounts", headers=auth)).json()
    card_acc = next(a for a in accounts if a["id"] == card["id"])
    assert float(card_acc["card_limit"]) == 8000

    # Automático de novo no mesmo dia: não roda.
    r = await client.post("/api/v1/openfinance/sync?auto=true", headers=auth)
    assert r.json()["ran"] is False

    # Lançamento apagado pela pessoa não volta numa nova sincronização.
    expense = next(t for t in items if t["kind"] == "expense")
    assert (await client.delete(f"/api/v1/transactions/{expense['id']}", headers=auth)).status_code in (200, 204)
    async with SessionLocal() as session:
        conn = await session.scalar(select(PluggyConnection))
        conn.last_sync_at = None
        conn.last_sync_day = None
        await session.commit()
    r = await client.post("/api/v1/openfinance/sync", headers=auth)
    assert r.json()["imported"] == 0

    # Aparece no histórico de importações, como as outras.
    batches = (await client.get("/api/v1/imports", headers=auth)).json()
    assert any(b["file_format"] == "pluggy" for b in batches)


async def test_expired_secret_and_disconnect(client, auth, fake):
    await _setup(client, auth)
    fake.expired = True
    r = await client.post("/api/v1/openfinance/sync?auto=true", headers=auth)
    assert r.status_code == 200 and r.json()["ran"] is False
    status = (await client.get("/api/v1/openfinance", headers=auth)).json()["connection"]
    assert status["status"] == "expired" and "venceu" in status["last_error"]

    assert (await client.delete("/api/v1/openfinance", headers=auth)).status_code == 204
    assert (await client.get("/api/v1/openfinance", headers=auth)).json()["connection"] is None
    async with SessionLocal() as session:
        assert await session.scalar(select(PluggyConnection)) is None


async def test_other_member_cannot_see_or_use_connection(client, auth, fake):
    await _setup(client, auth)
    from tests.conftest import register

    other = (await register(client, email="bia@porquinho.com.br")).json()["access_token"]
    headers = {"Authorization": f"Bearer {other}"}
    assert (await client.get("/api/v1/openfinance", headers=headers)).json()["connection"] is None
    assert (await client.post("/api/v1/openfinance/connect-token", headers=headers)).status_code == 404


async def _linked_bank(client, auth) -> str:
    data = await _setup(client, auth)
    link = next(a for a in data["connection"]["accounts"] if a["name"] == "Conta Nubank")
    r = await client.put(f"/api/v1/openfinance/accounts/{link['id']}", headers=auth, json={"create": True})
    return next(a for a in r.json()["connection"]["accounts"] if a["name"] == "Conta Nubank")["account"]["id"]


async def _bank_items(client, auth, account_id):
    page = (await client.get(f"/api/v1/transactions?account_id={account_id}", headers=auth)).json()
    return page["items"]


async def test_sync_skips_statement_twin_with_other_date(client, auth, fake):
    """O extrato traz a data da compra; o Open Finance, a do lançamento (1 dia depois): não duplica."""
    account_id = await _linked_bank(client, auth)
    yesterday = (TODAY - dt.timedelta(days=1)).isoformat()
    r = await client.post("/api/v1/transactions", headers=auth, json={
        "account_id": account_id, "date": yesterday, "description": "IFOOD RESTAURANTE", "amount": "-42.90",
        "kind": "expense"})
    assert r.status_code == 201, r.text

    r = await client.post("/api/v1/openfinance/sync", headers=auth)
    assert r.json()["imported"] == 1  # só o salário
    items = await _bank_items(client, auth, account_id)
    assert sorted((t["kind"], t["date"]) for t in items) == [("expense", yesterday), ("income", TODAY.isoformat())]


async def test_sync_removes_open_finance_twin_already_imported(client, auth, fake):
    account_id = await _linked_bank(client, auth)
    r = await client.post("/api/v1/openfinance/sync", headers=auth)
    assert r.json()["imported"] == 2

    # Depois chega o extrato com a data da compra (1 dia antes) e a categoria revisada.
    yesterday = (TODAY - dt.timedelta(days=1)).isoformat()
    await client.post("/api/v1/transactions", headers=auth, json={
        "account_id": account_id, "date": yesterday, "description": "IFOOD RESTAURANTE", "amount": "-42.90",
        "kind": "expense"})
    async with SessionLocal() as session:
        conn = await session.scalar(select(PluggyConnection))
        conn.last_sync_at = None
        await session.commit()
    await client.post("/api/v1/openfinance/sync", headers=auth)

    items = await _bank_items(client, auth, account_id)
    expenses = [t for t in items if t["kind"] == "expense"]
    assert len(expenses) == 1 and expenses[0]["date"] == yesterday



async def _resync() -> None:
    async with SessionLocal() as session:
        conn = await session.scalar(select(PluggyConnection))
        conn.last_sync_at = None
        conn.last_sync_day = None
        await session.commit()


async def test_card_open_bill_pending_then_posted(client, auth, fake):
    """Fatura aberta: compras PENDING entram; quando a fatura fecha o banco recria (outro id) e não duplica."""
    data = await _setup(client, auth)
    link = next(a for a in data["connection"]["accounts"] if a["name"] == "Nubank Ultravioleta")
    r = await client.put(f"/api/v1/openfinance/accounts/{link['id']}", headers=auth, json={"create": True})
    card_id = next(a for a in r.json()["connection"]["accounts"] if a["name"] == "Nubank Ultravioleta")["account"]["id"]
    yesterday = TODAY - dt.timedelta(days=1)
    fake.card_txs += [
        {"id": "c2", "providerId": "nb-9", "date": DAY, "amount": 120, "type": "DEBIT", "status": "PENDING",
         "description": "MERCADO BOM PRECO"},
        {"id": "c4", "date": DAY, "amount": 55, "type": "DEBIT", "status": "PENDING", "description": "PADARIA"},
    ]
    r = await client.post("/api/v1/openfinance/sync", headers=auth)
    assert r.json()["imported"] == 3, r.text
    items = await _bank_items(client, auth, card_id)
    assert sorted(float(t["amount"]) for t in items) == [-300, -120, -55]

    # A fatura fecha: o Pluggy apaga os pendentes e cria de novo, com id novo (e às vezes outra data).
    fake.card_txs = [fake.card_txs[0],
                     {"id": "c3", "providerId": "nb-9", "date": DAY, "amount": 120, "type": "DEBIT",
                      "status": "POSTED", "description": "MERCADO BOM PRECO"},
                     {"id": "c5", "date": yesterday.isoformat() + "T00:00:00.000Z", "amount": 55, "type": "DEBIT",
                      "status": "POSTED", "description": "PADARIA"}]
    await _resync()
    r = await client.post("/api/v1/openfinance/sync", headers=auth)
    assert r.json()["imported"] == 0, r.text
    items = await _bank_items(client, auth, card_id)
    assert len(items) == 3
    padaria = next(t for t in items if t["description"].upper().startswith("PADARIA"))
    assert padaria["date"] == yesterday.isoformat()

    # Uma sincronização a mais não muda nada.
    await _resync()
    r = await client.post("/api/v1/openfinance/sync", headers=auth)
    assert r.json()["imported"] == 0
    assert len(await _bank_items(client, auth, card_id)) == 3


def test_convert_keeps_card_pending_only():
    raw = [{"id": "a", "date": DAY, "amount": 10, "type": "DEBIT", "status": "PENDING", "description": "X"}]
    assert len(convert.transactions("CREDIT", raw)) == 1
    assert convert.transactions("BANK", raw) == []
    tx = convert.transactions("CREDIT", [dict(raw[0], providerId="p1")])[0]
    assert tx.external_id == "p:p1" and tx.alt_ids == ("p:p1", "a")


async def test_notices_before_things_expire(client, auth, fake):
    # Sem a data do painel: estimamos 180 dias a partir de hoje, sem aviso por enquanto.
    data = await _setup(client, auth)
    conn = data["connection"]
    assert conn["secret_expiry_estimated"] is True
    assert conn["secret_expires_on"] == (TODAY + dt.timedelta(days=180)).isoformat()
    assert conn["notices"] == []

    # Data informada (como no painel do Pluggy): faltando 10 dias, avisa.
    soon = (TODAY + dt.timedelta(days=10)).isoformat()
    r = await client.put("/api/v1/openfinance/secret-expiry", headers=auth, json={"secret_expires_on": soon})
    notices = r.json()["connection"]["notices"]
    assert len(notices) == 1 and "vence em 10 dias" in notices[0]["text"] and notices[0]["level"] == "soon"
    review = (await client.get("/api/v1/insights/review", headers=auth)).json()
    assert any("Client Secret" in n for n in review["open_finance"])

    # Autorização do banco vencendo em 5 dias também avisa.
    later = (TODAY + dt.timedelta(days=100)).isoformat()
    await client.put("/api/v1/openfinance/secret-expiry", headers=auth, json={"secret_expires_on": later})
    fake.consent = (TODAY + dt.timedelta(days=5)).isoformat() + "T12:00:00.000Z"
    r = await client.post("/api/v1/openfinance/items", headers=auth, json={"item_id": ITEM})
    notices = r.json()["connection"]["notices"]
    assert len(notices) == 1 and "autorização do banco (MeuPluggy) vence em 5 dias" in notices[0]["text"]

    # Venceu: aviso de vencido.
    fake.consent = (TODAY - dt.timedelta(days=1)).isoformat() + "T12:00:00.000Z"
    r = await client.post("/api/v1/openfinance/items", headers=auth, json={"item_id": ITEM})
    assert r.json()["connection"]["notices"][0]["level"] == "expired"


async def _split(client, auth, tx_id, parts):
    r = await client.put(f"/api/v1/transactions/{tx_id}/split", headers=auth,
                         json={"parts": [{"category_id": c, "amount": a} for c, a in parts]})
    assert r.status_code == 200, r.text


async def test_resync_keeps_split_parts(client, auth, fake):
    """Despesa e ganho divididos em categorias: a próxima sincronização não volta o valor cheio."""
    account_id = await _linked_bank(client, auth)
    assert (await client.post("/api/v1/openfinance/sync", headers=auth)).json()["imported"] == 2
    cats = {c["name"]: c["id"] for c in (await client.get("/api/v1/categories", headers=auth)).json()}
    items = await _bank_items(client, auth, account_id)
    salary = next(t for t in items if t["kind"] == "income")
    food = next(t for t in items if t["kind"] == "expense")
    await _split(client, auth, salary["id"], [(cats["Salário"], "2000.00"), (cats["Outros ganhos"], "500.00")])
    await _split(client, auth, food["id"], [(cats["Restaurantes e delivery"], "30.00"), (cats["Lazer"], "12.90")])

    for _ in range(2):
        await _resync()
        assert (await client.post("/api/v1/openfinance/sync", headers=auth)).json()["imported"] == 0
    items = await _bank_items(client, auth, account_id)
    assert sorted(float(t["amount"]) for t in items) == [-30, -12.9, 500, 2000]


async def test_resync_adjusts_first_part_when_bank_total_changes(client, auth, fake):
    account_id = await _linked_bank(client, auth)
    await client.post("/api/v1/openfinance/sync", headers=auth)
    cats = {c["name"]: c["id"] for c in (await client.get("/api/v1/categories", headers=auth)).json()}
    food = next(t for t in await _bank_items(client, auth, account_id) if t["kind"] == "expense")
    await _split(client, auth, food["id"], [(cats["Restaurantes e delivery"], "30.00"), (cats["Lazer"], "12.90")])
    fake.bank_txs[1]["amount"] = 45.9  # o banco corrigiu o total
    await _resync()
    await client.post("/api/v1/openfinance/sync", headers=auth)
    amounts = sorted(float(t["amount"]) for t in await _bank_items(client, auth, account_id) if t["kind"] == "expense")
    assert amounts == [-33, -12.9]


async def test_split_statement_entry_is_not_duplicated(client, auth, fake):
    """Lançamento do extrato já dividido: o Open Finance casa pelo total da divisão e não duplica."""
    account_id = await _linked_bank(client, auth)
    cats = {c["name"]: c["id"] for c in (await client.get("/api/v1/categories", headers=auth)).json()}
    r = await client.post("/api/v1/transactions", headers=auth, json={
        "account_id": account_id, "date": TODAY.isoformat(), "description": "IFOOD RESTAURANTE",
        "amount": "-42.90", "kind": "expense"})
    await _split(client, auth, r.json()["id"], [(cats["Restaurantes e delivery"], "30.00"), (cats["Lazer"], "12.90")])
    assert (await client.post("/api/v1/openfinance/sync", headers=auth)).json()["imported"] == 1  # só o salário
    amounts = sorted(float(t["amount"]) for t in await _bank_items(client, auth, account_id) if t["kind"] == "expense")
    assert amounts == [-30, -12.9]
