from decimal import Decimal as D

import httpx
import pytest

from app.modules.crypto import http as crypto_http
from app.modules.crypto import pricing
from tests.test_stocks import handler

API = "/api/v1"


@pytest.fixture(autouse=True)
def fake_quotes(monkeypatch):
    pricing.clear_cache()
    monkeypatch.setattr(crypto_http, "client_factory", lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)))


async def test_wealth_and_tax_report(client, auth):
    async def trade(**body):
        resp = await client.post(f"{API}/stocks/trades", json=body, headers=auth)
        assert resp.status_code == 201, resp.text

    await trade(ticker="PETR4", asset_type="acao", side="buy", date="2025-06-10", quantity="100", price="30")
    await trade(ticker="HGLG11", asset_type="fii", side="buy", date="2026-01-10", quantity="10", price="150")
    await client.post(f"{API}/stocks/incomes", json={"ticker": "HGLG11", "kind": "rendimento", "date": "2026-02-15",
                                                     "amount": "11.00"}, headers=auth)
    await client.post(f"{API}/investments/reserve/movements", json={"kind": "deposit", "amount": "5000.00",
                                                                    "date": "2025-12-01"}, headers=auth)
    await client.post(f"{API}/financings", json={"name": "Moto", "principal": "12000.00", "annual_rate": "12",
                                                 "term_months": 24, "first_due": "2026-01-10"}, headers=auth)

    data = (await client.get(f"{API}/wealth", headers=auth)).json()
    parts = {p["key"]: D(p["value"]) for p in data["parts"]}
    assert parts["reserve"] == D("5000.00")
    assert parts["stocks"] == D("100") * D("38.5") + D("10") * D("160")  # cotações do teste de ações
    # Sem bem ligado: entra o que já foi pago (amortizado), não a dívida.
    assert parts["debts"] == 0 and D("0") < parts["paid"] < D("12000")
    assert D(data["total"]) == parts["reserve"] + parts["stocks"] + parts["crypto"] + parts["paid"]
    assert len(data["history"]) == 1 and data["change"] is None

    ir = (await client.get(f"{API}/tax-report", params={"year": 2026}, headers=auth)).json()
    by_name = {a["name"]: a for a in ir["assets"]}
    assert (by_name["PETR4"]["previous"], by_name["PETR4"]["current"]) == ("3000.00", "3000.00")
    assert by_name["PETR4"]["code"] == "01" and by_name["HGLG11"]["group"].startswith("07")
    assert (by_name["HGLG11"]["previous"], by_name["HGLG11"]["current"]) == ("0.00", "1500.00")
    assert by_name["Reserva de emergência"]["previous"] == "5000.00"
    assert ir["incomes_total"] == {"rendimento": "11.00"}
    [moto] = ir["debts"]
    assert moto["previous"] == "0.00" and D(moto["current"]) < D("12000")
