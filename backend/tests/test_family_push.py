import os

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from app.core.db import SessionLocal
from app.modules.push import service as push
from app.modules.push import webpush
from app.modules.reminders import service as reminders
from tests.test_groups import _group, _in, _invite, _user
from tests.test_planning_reports import _cats, _month, _tx

API = "/api/v1"


def _browser_keys():
    key = ec.generate_private_key(ec.SECP256R1())
    pub = key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return key, webpush.b64u(pub), webpush.b64u(os.urandom(16))


def test_webpush_encryption_roundtrip():
    key, p256dh, auth = _browser_keys()
    body = webpush.encrypt(b'{"title":"Porquinho"}', p256dh, auth)
    assert webpush.decrypt(body, key, auth) == b'{"title":"Porquinho"}'
    pem, public = webpush.new_vapid_keys()
    assert len(webpush.unb64u(public)) == 65
    assert webpush.vapid_header("https://push.example.com/abc", pem, "mailto:a@b.com").startswith("vapid t=")


async def _subscribe(client, headers, n=1):
    _, p256dh, auth = _browser_keys()
    resp = await client.post(f"{API}/push/subscribe", json={"endpoint": f"https://push.example.com/{n}",
                                                             "p256dh": p256dh, "auth": auth}, headers=headers)
    assert resp.status_code == 204, resp.text


async def test_family_spending_split_from_statement_and_push(client, auth):
    fam = await _group(client, auth, "Casa")
    invite = await _invite(client, _in(auth, fam))
    bia = await _user(client, "bia.push@porquinho.com.br", "Bia Lima")
    await client.post(f"{API}/invites/{invite['token']}/accept", headers=bia)
    cats = await _cats(client, auth)

    # A Ana cadastra as duas contas e lança tudo, mas uma conta é da Bia (titular): conta para a Bia.
    bia_id = (await client.get(f"{API}/auth/me", headers=bia)).json()["user"]["id"]
    ana_acc = (await client.post(f"{API}/accounts", json={"name": "Nubank Ana", "type": "checking"},
                                 headers=_in(auth, fam))).json()["id"]
    created = (await client.post(f"{API}/accounts", json={"name": "Itaú Bia", "type": "checking",
                                                          "owner_id": bia_id}, headers=_in(auth, fam))).json()
    assert created["owner"]["name"] == "Bia Lima"
    bia_acc = created["id"]
    outsider = await _user(client, "eva.push@porquinho.com.br", "Eva")
    eva_id = (await client.get(f"{API}/auth/me", headers=outsider)).json()["user"]["id"]
    bad = await client.patch(f"{API}/accounts/{bia_acc}", json={"owner_id": eva_id}, headers=_in(auth, fam))
    assert bad.status_code == 422
    day = _month(0).replace(day=1)
    await _tx(client, _in(auth, fam), ana_acc, day, "-300.00", "expense", "MERCADO", category_id=cats["Mercado"])
    await _tx(client, _in(auth, fam), bia_acc, day, "-100.00", "expense", "FARMACIA")
    members = (await client.get(f"{API}/dashboard/members", headers=_in(auth, fam))).json()
    assert [(m["name"], m["expense"], m["share"]) for m in members] == [
        ("Ana Souza", "300.00", "0.7500"), ("Bia Lima", "100.00", "0.2500")]

    # Notificações: Bia ativa no celular; Ana divide uma compra do extrato e a Bia é avisada.
    assert len((await client.get(f"{API}/push/key", headers=bia)).json()["public_key"]) > 80
    await _subscribe(client, bia)
    assert (await client.post(f"{API}/push/test", headers=bia)).json() == {"sent": 1}

    sid = (await client.post(f"{API}/splits", json={"name": "Churrasco"}, headers=auth)).json()["id"]
    token = (await client.post(f"{API}/splits/{sid}/invites", headers=auth)).json()["token"]
    await client.post(f"{API}/split-invites/{token}/accept", json={}, headers=bia)
    items = (await client.get(f"{API}/transactions", headers=_in(auth, fam))).json()["items"]
    tx_id = next(t["id"] for t in items if t["description"] == "MERCADO")
    push.outbox.clear()
    resp = await client.post(f"{API}/splits/{sid}/expenses", json={"description": "MERCADO", "amount": "300.00",
                                                                   "transaction_id": tx_id}, headers=auth)
    assert resp.status_code == 201, resp.text
    assert resp.json()["expenses"][0]["transaction_id"] == tx_id
    assert push.outbox[-1]["title"] == "Churrasco" and "R$ 300,00" in push.outbox[-1]["body"]
    again = await client.post(f"{API}/splits/{sid}/expenses", json={"description": "MERCADO", "amount": "300.00",
                                                                    "transaction_id": tx_id}, headers=auth)
    assert again.status_code == 409

    # Aviso diário de orçamento (uma vez só).
    await client.put(f"{API}/budgets/{cats['Mercado']}", json={"amount": "320.00"}, headers=_in(auth, fam))
    push.outbox.clear()
    async with SessionLocal() as session:
        assert await reminders.push_daily(session) >= 1
        assert any("Mercado" in m["body"] for m in push.outbox)
        assert await reminders.push_daily(session) == 0

    assert (await client.post(f"{API}/push/unsubscribe", json={"endpoint": "https://push.example.com/1"},
                              headers=bia)).status_code == 204
    assert (await client.post(f"{API}/push/test", headers=bia)).json() == {"sent": 0}
