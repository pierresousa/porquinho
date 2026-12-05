import datetime as dt
import math

import httpx
import pytest

from app.modules.crypto import analysis, pricing
from app.modules.crypto import http as crypto_http

API = "/api/v1"
calls = {"coinbase": 0}


def synthetic_close(day: dt.date) -> float:
    t = (day - analysis.BTC_START).days
    return 300 * math.exp(t / 900) * (1.6 + math.sin(2 * math.pi * (t - 200) / 1461))


def handler(request: httpx.Request) -> httpx.Response:
    params = dict(request.url.params)
    if request.url.host == "api.exchange.coinbase.com":
        calls["coinbase"] += 1
        start = dt.date.fromisoformat(params["start"][:10])
        end = dt.date.fromisoformat(params["end"][:10])
        rows, day = [], start
        while day < end:
            c = synthetic_close(day)
            rows.append([int(dt.datetime.combine(day, dt.time(), dt.UTC).timestamp()), c * 0.97, c * 1.03, c, c, 1])
            day += dt.timedelta(days=1)
        return httpx.Response(200, json=list(reversed(rows)))
    if request.url.host == "api.bcb.gov.br":
        start = dt.datetime.strptime(params["dataInicial"], "%d/%m/%Y").date()
        end = dt.datetime.strptime(params["dataFinal"], "%d/%m/%Y").date()
        rows, day = [], start
        while day <= end:
            rows.append({"data": day.strftime("%d/%m/%Y"), "valor": "5.00"})
            day += dt.timedelta(days=1)
        return httpx.Response(200, json=rows)
    return httpx.Response(404)


@pytest.fixture(autouse=True)
def fake_internet(monkeypatch):
    calls["coinbase"] = 0
    monkeypatch.setattr(crypto_http, "client_factory", lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(pricing, "THROTTLE_SECONDS", 0)

    async def no_live(session, currency):
        return None

    monkeypatch.setattr(analysis, "live_price", no_live)  # cotação de agora: testada à parte


# ------------------------------------------------------------------ unidade


def test_moving_averages():
    assert analysis.sma([1, 2, 3, 4], 2) == [None, 1.5, 2.5, 3.5]
    days = [dt.date(2020, 1, 1) + dt.timedelta(days=i) for i in range(1500)]
    weekly = analysis.weekly_sma(days, [10.0] * len(days))
    assert weekly[0] is None and weekly[-1] == pytest.approx(10.0)


def test_cycle_phase_by_halving_calendar():
    expected = {
        dt.date(2024, 10, 20): "alta",
        dt.date(2025, 8, 1): "distribuicao",
        dt.date(2026, 3, 1): "baixa",
        dt.date(2027, 1, 1): "acumulacao",
    }
    for day, key in expected.items():
        assert analysis.cycle_phase(day)["key"] == key
    assert analysis.cycle_phase(dt.date(2026, 11, 22))["last_halving"] == dt.date(2024, 4, 19)


def test_zones():
    assert analysis.zone_for(70, 100, 60, False)["key"] == "compra"  # Mayer 0,7
    assert analysis.zone_for(55, 100, 60, False)["key"] == "compra_forte"  # e abaixo da 200 semanas
    assert analysis.zone_for(100, 100, 60, False)["key"] == "neutra"
    assert analysis.zone_for(200, 100, 60, False)["key"] == "atencao"
    assert analysis.zone_for(250, 100, 60, False)["key"] == "venda"
    assert analysis.zone_for(120, 100, 60, True)["key"] == "venda"  # Pi Cycle recente


# ---------------------------------------------------------------------- API


async def test_btc_analysis_endpoint(client, auth):
    resp = await client.get(f"{API}/crypto/analysis/btc", params={"range": "1y"}, headers=auth)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    first_calls = calls["coinbase"]
    assert first_calls >= 10  # histórico completo desde 2015, em blocos de 300 dias

    assert data["currency"] == "USD" and "recomendação" in data["disclaimer"]
    assert 360 <= len(data["points"]) <= 370
    assert data["phase"]["key"] in analysis.PHASES
    assert data["zone"]["key"] in {"compra_forte", "compra", "neutra", "atencao", "venda"}
    assert data["mayer"] == pytest.approx(data["price"] / data["sma200"], rel=1e-2)
    assert all(m["date"] >= data["points"][0]["date"] for m in data["markers"])

    full = (await client.get(f"{API}/crypto/analysis/btc", params={"range": "all"}, headers=auth)).json()
    assert len(full["points"]) > 4000
    assert {m["kind"] for m in full["markers"]} >= {"halving", "high", "low", "buy"}
    assert calls["coinbase"] == first_calls  # já estava no banco: nada novo foi buscado

    brl = (await client.get(f"{API}/crypto/analysis/btc", params={"range": "1y", "currency": "brl"},
                            headers=auth)).json()
    assert brl["currency"] == "BRL"
    assert brl["price"] == pytest.approx(data["price"] * 5, rel=1e-3)


async def test_btc_analysis_uses_price_of_now(client, auth, monkeypatch):
    async def live(session, currency):
        return 123456.0 if currency == "usd" else 600000.0

    monkeypatch.setattr(analysis, "live_price", live)
    data = (await client.get(f"{API}/crypto/analysis/btc", params={"range": "1y"}, headers=auth)).json()
    assert data["live"] is True and data["price"] == 123456.0
    assert data["as_of"] == dt.date.today().isoformat() and data["updated_at"]
    brl = (await client.get(f"{API}/crypto/analysis/btc", params={"range": "1y", "currency": "brl"},
                            headers=auth)).json()
    assert brl["price"] == 600000.0


async def test_btc_analysis_requires_login(client):
    assert (await client.get(f"{API}/crypto/analysis/btc")).status_code == 401
