from decimal import Decimal

API = "/api/v1"


async def test_rates_from_central_bank(client, auth, monkeypatch):
    from app.modules.financing import payoff

    async def fake():
        return Decimal("15.00"), "bcb"

    monkeypatch.setattr(payoff, "current_selic", fake)
    data = (await client.get(f"{API}/rates", headers=auth)).json()
    assert data == {"selic": "15.00", "cdi": "14.90", "source": "bcb"}
