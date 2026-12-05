import datetime as dt

from tests.test_planning_reports import _account, _month, _tx

API = "/api/v1"


async def test_month_review_lists_pending_items(client, auth):
    acc = await _account(client, auth)
    start = _month(0)
    second = start + dt.timedelta(days=1) if dt.date.today().day > 1 else start
    await _tx(client, auth, acc, start, "-87.40", "expense", "Xyz Mercadinho")
    await _tx(client, auth, acc, second, "-87.40", "expense", "Xyz Mercadinho")
    await _tx(client, auth, acc, start, "-15.00", "expense", "Qwerty Loja")

    data = (await client.get(f"{API}/insights/review", headers=auth)).json()
    assert data["month"] == start.strftime("%Y-%m")
    assert data["uncategorized_count"] >= 1
    [pair] = data["duplicates"]
    assert pair["a"]["amount"] == pair["b"]["amount"] == "-87.40"
    assert data["open_items"] >= 2

    # "Não é duplicata" some da lista.
    resp = await client.post(f"{API}/insights/review/not-duplicate", json={"key": pair["key"]}, headers=auth)
    assert resp.status_code == 204
    assert (await client.get(f"{API}/insights/review", headers=auth)).json()["duplicates"] == []
    bad = await client.post(f"{API}/insights/review/not-duplicate", json={"key": "outra"}, headers=auth)
    assert bad.status_code == 422


async def test_statement_reminder_only_in_its_month(client, auth, monkeypatch):
    """O aviso "importe o extrato de novembro" não aparece ao revisar outubro."""
    import uuid

    from app.modules.insights import review as review_service
    from app.modules.reminders.service import Reminder

    prev_end = _month(0) - dt.timedelta(days=1)
    reminder = Reminder(key="checking:x", account_id=uuid.uuid4(), account_name="Conta", kind="checking",
                        since=prev_end, text="Importe o extrato.")

    async def fake_pending(session, workspace_id, today=None):
        return [reminder]

    monkeypatch.setattr(review_service.reminders, "pending", fake_pending)
    current = (await client.get(f"{API}/insights/review", headers=auth)).json()
    assert len(current["statements"]) == 1
    last = (await client.get(f"{API}/insights/review?month={_month(-1):%Y-%m}", headers=auth)).json()
    assert len(last["statements"]) == 1  # o mês do próprio extrato
    older = (await client.get(f"{API}/insights/review?month={_month(-2):%Y-%m}", headers=auth)).json()
    assert older["statements"] == []
