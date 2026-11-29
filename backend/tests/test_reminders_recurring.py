import datetime as dt

from app.core import mailer
from app.core.db import SessionLocal
from app.modules.reminders import service as reminders
from tests.test_imports_api import _account, _commit_payload, _preview
from tests.test_parsers import NUBANK_CARD_CSV, NUBANK_CHECKING_CSV
from tests.test_planning_reports import _cats, _month, _tx

API = "/api/v1"


async def test_bill_suggestions_from_statements(client, auth):
    acc = (await client.post(f"{API}/accounts", json={"name": "Conta", "type": "checking"}, headers=auth)).json()["id"]
    cats = await _cats(client, auth)
    for offset, (net, light) in zip((-4, -3, -2, -1), (("99.90", "180.00"), ("99.90", "210.40"),
                                                         ("99.90", "195.10"), ("109.90", "201.00")), strict=True):
        m = _month(offset)
        await _tx(client, auth, acc, m.replace(day=12), f"-{net}", "expense", f"PAG*NETFLIX.COM {offset}",
                  category_id=cats["Assinaturas"])
        await _tx(client, auth, acc, m.replace(day=20), f"-{light}", "expense", "DEB AUT ENEL CE")
        await _tx(client, auth, acc, m.replace(day=3 + abs(offset)), "-37.00", "expense", f"IFOOD {abs(offset)}")
        await _tx(client, auth, acc, m.replace(day=9 + abs(offset)), "-412.00", "expense", "IFOOD")
    data = (await client.get(f"{API}/bills/suggestions", headers=auth)).json()
    by_key = {s["key"]: s for s in data}
    assert {"NETFLIX COM", "ENEL CE"} <= set(by_key)
    assert "IFOOD" not in by_key  # valores muito diferentes: não é conta fixa
    assert by_key["ENEL CE"]["day_of_month"] == 20 and by_key["ENEL CE"]["months"] == 4
    assert by_key["NETFLIX COM"]["amount"] == "109.90"

    # Cadastrar uma tira a sugestão; recusar a outra também.
    s = by_key["ENEL CE"]
    await client.post(f"{API}/bills", json={"description": s["description"], "amount": s["median"],
                                            "day_of_month": s["day_of_month"]}, headers=auth)
    assert (await client.post(f"{API}/bills/suggestions/dismiss", json={"key": "NETFLIX COM"},
                              headers=auth)).status_code == 204
    keys = {s["key"] for s in (await client.get(f"{API}/bills/suggestions", headers=auth)).json()}
    assert not keys & {"NETFLIX COM", "ENEL CE"}


async def test_import_reminders_and_email(client, auth):
    checking = await _account(client, auth)
    card = await _account(client, auth, "credit_card")
    for account, content in ((checking, NUBANK_CHECKING_CSV), (card, NUBANK_CARD_CSV)):
        preview = (await _preview(client, auth, account, content.encode())).json()
        assert (await client.post(f"{API}/imports/commit", json=_commit_payload(preview), headers=auth)).status_code == 201
        if account == card:
            closing = dt.date.fromisoformat(preview["period_end"] or max(i["date"] for i in preview["items"]))

    me = (await client.get(f"{API}/auth/me", headers=auth)).json()
    ws = me["workspaces"][0]["id"]
    async with SessionLocal() as session:
        soon = await reminders.pending(session, ws, today=closing + dt.timedelta(days=10))
        assert "card" not in {r.kind for r in soon}
        later = await reminders.pending(session, ws, today=closing + dt.timedelta(days=40))
        assert "card" in {r.kind for r in later}

    assert (await client.get(f"{API}/reminders", headers=auth)).status_code == 200

    mailer.outbox.clear()
    async with SessionLocal() as session:
        assert await reminders.send_emails(session, today=closing + dt.timedelta(days=40)) == 1
        assert mailer.outbox[-1]["subject"] == "Hora de importar seus extratos"
        assert await reminders.send_emails(session, today=closing + dt.timedelta(days=40)) == 0  # não repete
    assert (await client.post(f"{API}/internal/reminders/run")).status_code == 404  # sem o segredo
    ran = await client.post(f"{API}/internal/reminders/run", headers={"X-Cron-Secret": "cron-de-teste"})
    assert ran.status_code == 200 and "sent" in ran.json()

    # Quem desliga não recebe.
    await client.patch(f"{API}/auth/me", json={"notify_email": False}, headers=auth)
    assert (await client.get(f"{API}/auth/me", headers=auth)).json()["user"]["notify_email"] is False
