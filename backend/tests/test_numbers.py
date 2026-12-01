import datetime as dt
from decimal import Decimal as D

from app.shared.numbers import br, clean
from tests.test_planning_reports import _account, _tx

API = "/api/v1"


def test_no_scientific_notation():
    assert br(D("40.00")) == "40"
    assert br(D("12.50")) == "12,5"
    assert str(clean(D("100.000000"))) == "100"
    assert str(clean(D("0.00012000"))) == "0.00012"


async def test_month_close_goal_text(client, auth):
    resp = await client.patch(f"{API}/workspaces/current", json={"savings_goal_pct": "40.00"}, headers=auth)
    assert resp.status_code == 200, resp.text
    acc = await _account(client, auth)
    first = dt.date.today().replace(day=1)
    last = (first - dt.timedelta(days=1)).replace(day=5)
    await _tx(client, auth, acc, last, "1000.00", "income", "Salário")
    await _tx(client, auth, acc, last, "-900.00", "expense", "Mercado")
    close = (await client.get(f"{API}/insights/month-close", params={"month": last.strftime("%Y-%m")},
                              headers=auth)).json()
    assert "meta de 40%" in close["headline"] and "E+" not in close["headline"]
