import datetime as dt
from decimal import Decimal

import httpx
import pytest

from app.modules.crypto import http as crypto_http
from app.modules.stocks.engine import Trade, monthly_tax, positions
from app.modules.stocks.schemas import clean_ticker

API = "/api/v1"
D = Decimal
PRICES = {"PETR4": (38.5, 38.0, "Petróleo Brasileiro S.A. - Petrobras"), "HGLG11": (160.0, 161.0, "CSHG Logística")}


def T(ticker, kind, side, day, qty, price, fees="0"):  # noqa: N802
    return Trade(ticker, kind, side, day, D(qty), D(price), D(fees))


def test_average_price_split_and_realized():
    book, sales = positions([
        T("PETR4", "acao", "buy", dt.date(2026, 1, 5), "100", "30", "5"),
        T("PETR4", "acao", "buy", dt.date(2026, 2, 5), "100", "40", "5"),
        T("PETR4", "acao", "sell", dt.date(2026, 3, 5), "50", "50", "5"),
        T("PETR4", "acao", "split", dt.date(2026, 6, 1), "2", "0"),
    ])
    p = book["PETR4"]
    assert p.quantity == D("300") and p.average.quantize(D("0.0001")) == D("17.5250")
    assert p.realized == D("742.50") and sales[0].gross == D("2500")


def test_monthly_tax_rules():
    _, sales = positions([
        T("VALE3", "acao", "buy", dt.date(2026, 1, 5), "1000", "60"),
        T("VALE3", "acao", "sell", dt.date(2026, 4, 5), "500", "50"),   # vende 25 mil com prejuízo de 5 mil
        T("VALE3", "acao", "sell", dt.date(2026, 5, 6), "500", "70"),   # vende 35 mil com lucro de 5 mil
        T("HGLG11", "fii", "buy", dt.date(2026, 1, 5), "10", "150"),
        T("HGLG11", "fii", "sell", dt.date(2026, 5, 7), "10", "170"),  # FII: 20% sobre 200
        T("ITSA4", "acao", "buy", dt.date(2026, 6, 1), "1000", "10"),
        T("ITSA4", "acao", "sell", dt.date(2026, 6, 20), "1000", "12"),  # vende 12 mil: lucro isento
        T("IVVB11", "etf", "buy", dt.date(2026, 6, 1), "10", "300"),
        T("IVVB11", "etf", "sell", dt.date(2026, 7, 2), "10", "306"),  # ETF: 15% sem isenção → R$ 9 (< R$ 10)
    ])
    months = {m.month: m for m in monthly_tax(sales)}
    assert months["2026-04"].exempt is False and months["2026-04"].tax == 0
    assert months["2026-04"].losses_after["comum"] == D("5000.00")
    may = months["2026-05"]
    assert may.taxable == {"comum": D("0"), "fii": D("200")} and may.tax == D("40.00")
    assert may.irrf == D("1.84") and may.darf == D("38.16")
    june = months["2026-06"]
    assert june.exempt and june.exempt_profit == D("2000") and june.tax == 0
    july = months["2026-07"]
    assert july.tax == D("9.00") and july.darf == 0 and july.carried == D("8.85")


def test_ticker_validation():
    assert clean_ticker(" petr4f ") == "PETR4"
    assert clean_ticker("HGLG11.SA") == "HGLG11"
    with pytest.raises(ValueError):
        clean_ticker("PETROBRAS")


def handler(request: httpx.Request) -> httpx.Response:
    if request.url.host == "query1.finance.yahoo.com":
        ticker = request.url.path.split("/")[-1].removesuffix(".SA")
        if ticker not in PRICES:
            return httpx.Response(404, json={"chart": {"result": None}})
        price, prev, name = PRICES[ticker]
        meta = {"regularMarketPrice": price, "chartPreviousClose": prev, "longName": name}
        return httpx.Response(200, json={"chart": {"result": [{"meta": meta}]}})
    return httpx.Response(404, json={})


@pytest.fixture(autouse=True)
def fake_quotes(monkeypatch):
    monkeypatch.setattr(crypto_http, "client_factory", lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)))


async def test_stocks_api(client, auth):
    empty = (await client.get(f"{API}/stocks", headers=auth)).json()
    assert empty["positions"] == [] and empty["exemption_left"] == "20000.00"

    quote = (await client.get(f"{API}/stocks/quote/petr4", headers=auth)).json()
    assert quote["price"] == "38.500000" or D(quote["price"]) == D("38.5")
    assert quote["suggested_type"] == "acao" and "Petrobras" in quote["name"]

    async def trade(**body):
        return await client.post(f"{API}/stocks/trades", json=body, headers=auth)

    resp = await trade(ticker="PETR4", asset_type="acao", side="buy", date="2026-01-10", quantity="100", price="30",
                       fees="4.90")
    assert resp.status_code == 201, resp.text
    await trade(ticker="HGLG11", asset_type="fii", side="buy", date="2026-01-10", quantity="10", price="150")
    too_much = await trade(ticker="PETR4", asset_type="acao", side="sell", date="2026-02-10", quantity="500",
                           price="35")
    assert too_much.status_code == 422 and "100" in too_much.json()["detail"]
    bad = await trade(ticker="XPTO", asset_type="acao", side="buy", date="2026-01-10", quantity="1", price="1")
    assert bad.status_code == 422

    data = (await trade(ticker="PETR4", asset_type="acao", side="sell", date="2026-03-10", quantity="40",
                        price="35")).json()
    pos = {p["ticker"]: p for p in data["positions"]}
    assert D(pos["PETR4"]["quantity"]) == 60 and pos["PETR4"]["average_price"] == "30.0490"
    assert pos["PETR4"]["value"] == "2310.00" and pos["HGLG11"]["value"] == "1600.00"
    assert D(pos["PETR4"]["weight"]) + D(pos["HGLG11"]["weight"]) == 1
    assert data["realized_year"] == "198.04"  # 1.400 − 40 × 30,049
    assert {a["asset_type"] for a in data["allocation"]} == {"acao", "fii"}
    march = next(m for m in data["tax_months"] if m["month"] == "2026-03")
    assert march["exempt"] and march["exempt_profit"] == "198.04" and march["darf"] == "0.00"

    resp = await client.post(f"{API}/stocks/incomes", json={"ticker": "HGLG11", "kind": "rendimento",
                                                             "date": dt.date.today().isoformat(), "amount": "11.00"},
                             headers=auth)
    data = resp.json()
    assert data["incomes_12m"] == "11.00"
    hglg = next(p for p in data["positions"] if p["ticker"] == "HGLG11")
    assert hglg["incomes_12m"] == "11.00" and hglg["yield_on_cost_12m"] == "0.0073"

    # Não dá para apagar a compra se a venda depende dela.
    buy_id = next(t["id"] for t in data["trades"] if t["ticker"] == "PETR4" and t["side"] == "buy")
    assert (await client.delete(f"{API}/stocks/trades/{buy_id}", headers=auth)).status_code == 422
    income_id = data["incomes"][0]["id"]
    assert (await client.delete(f"{API}/stocks/incomes/{income_id}", headers=auth)).status_code == 204
