import datetime as dt

from app.modules.push import service as push
from app.core.db import SessionLocal
from app.modules.reminders import service as reminders
from tests.test_family_push import _subscribe
from tests.test_imports_api import _account, _commit_payload, _preview
from tests.test_parsers import NUBANK_CARD_CSV

API = "/api/v1"


async def test_calendar_month_and_eve_push(client, auth):
    today = dt.date.today()
    month = today.strftime("%Y-%m")
    bill = await client.post(f"{API}/bills", json={"description": "Internet", "amount": "120.00", "day_of_month": 10},
                             headers=auth)
    assert bill.status_code == 201, bill.text
    fin = await client.post(f"{API}/financings", json={
        "name": "Casa", "principal": "100000.00", "annual_rate": "10", "term_months": 120,
        "first_due": today.replace(day=15).isoformat()}, headers=auth)
    assert fin.status_code == 201, fin.text

    data = (await client.get(f"{API}/calendar", params={"month": month}, headers=auth)).json()
    kinds = {e["kind"]: e for e in data["events"]}
    assert kinds["bill"]["date"] == today.replace(day=10).isoformat() and kinds["bill"]["amount"] == "120.00"
    assert kinds["financing"]["date"] == today.replace(day=15).isoformat()
    assert kinds["financing"]["title"].startswith("Prestação Casa")

    # Fatura do cartão importada (fecha 31/10, vence 07/11) e as parcelas que ainda vão cair.
    card = await _account(client, auth, "credit_card")
    await client.patch(f"{API}/accounts/{card}", json={"card_due_day": 7}, headers=auth)
    preview = (await _preview(client, auth, card, NUBANK_CARD_CSV.encode())).json()
    await client.post(f"{API}/imports/commit", json=_commit_payload(preview), headers=auth)
    nov = (await client.get(f"{API}/calendar", params={"month": "2026-11"}, headers=auth)).json()
    [inv] = [e for e in nov["events"] if e["kind"] == "card"]
    assert (inv["date"], inv["amount"], inv["estimated"]) == ("2026-11-07", "369.61", False)
    dec = (await client.get(f"{API}/calendar", params={"month": "2026-12"}, headers=auth)).json()
    [nxt] = [e for e in dec["events"] if e["kind"] == "card"]
    assert (nxt["date"], nxt["amount"], nxt["estimated"]) == ("2026-12-07", "364.51", True)

    # Na véspera da conta fixa, notificação no celular (uma vez só).
    await _subscribe(client, auth)
    push.outbox.clear()
    eve = today.replace(day=9)
    async with SessionLocal() as session:
        await reminders.push_daily(session, eve)
        assert any(m["title"] == "Vence amanhã" and "Internet" in m["body"] for m in push.outbox)
        count = len(push.outbox)
        await reminders.push_daily(session, eve)
        assert len(push.outbox) == count
