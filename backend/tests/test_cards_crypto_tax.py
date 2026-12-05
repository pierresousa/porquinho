import datetime as dt
import uuid
from decimal import Decimal as D

from app.core.db import SessionLocal
from app.modules.cards.service import due_for
from app.modules.crypto import pricing
from app.modules.crypto import taxes
from app.modules.crypto.models import CryptoMovement, CryptoWallet
from app.modules.transactions.models import Transaction
from tests.test_imports_api import _account, _commit_payload, _preview
from tests.test_parsers import NUBANK_CARD_CSV

API = "/api/v1"


async def _ws(client, auth) -> str:
    return (await client.get(f"{API}/auth/me", headers=auth)).json()["workspaces"][0]["id"]


def test_due_date_rules():
    assert due_for(dt.date(2026, 10, 31), 7) == (dt.date(2026, 11, 7), False)
    assert due_for(dt.date(2026, 10, 3), 10) == (dt.date(2026, 10, 10), False)
    assert due_for(dt.date(2026, 1, 25), 31) == (dt.date(2026, 1, 31), False)
    assert due_for(dt.date(2026, 10, 31), None) == (dt.date(2026, 11, 7), True)


async def test_card_invoices_paid_and_limit(client, auth):
    card = await _account(client, auth, "credit_card")
    checking = await _account(client, auth)
    resp = await client.patch(f"{API}/accounts/{card}", json={"card_limit": "5000.00", "card_due_day": 7}, headers=auth)
    assert resp.status_code == 200, resp.text
    assert (resp.json()["card_limit"], resp.json()["card_due_day"]) == ("5000.00", 7)

    preview = (await _preview(client, auth, card, NUBANK_CARD_CSV.encode())).json()
    commit = await client.post(f"{API}/imports/commit", json=_commit_payload(preview), headers=auth)
    assert commit.status_code == 201, commit.text

    [c] = (await client.get(f"{API}/cards", headers=auth)).json()
    [inv] = c["invoices"]
    # Compras − estorno; o "pagamento recebido" fica de fora.
    assert (inv["total"], inv["due"], inv["due_estimated"]) == ("369.61", "2026-11-07", False)
    assert inv["installments"] == "364.51"
    # Parcela 8/12: faltam 4 (nov–fev) ocupando o limite.
    assert [f["month"] for f in c["future"]] == ["2026-11", "2026-12", "2027-01", "2027-02"]
    assert c["future_total"] == "1458.04"

    # Ainda não paga: a fatura também ocupa o limite.
    assert inv["status"] in ("open", "overdue")
    assert c["used"] == "1827.65" and c["available"] == "3172.35"

    # "Pagamento de fatura" na conta corrente com o mesmo valor → paga.
    ws = await _ws(client, auth)
    async with SessionLocal() as session:
        session.add(Transaction(workspace_id=uuid.UUID(ws), account_id=uuid.UUID(checking), date=dt.date(2026, 11, 6),
                                amount=D("-369.61"), kind="card_payment", description="Pagamento de fatura"))
        await session.commit()
    [c] = (await client.get(f"{API}/cards", headers=auth)).json()
    [inv] = c["invoices"]
    assert (inv["status"], inv["paid_on"]) == ("paid", "2026-11-06")
    assert c["used"] == "1458.04"


def test_progressive_brackets_and_due():
    assert taxes.progressive(D("10000")) == D("1500.00")
    assert taxes.progressive(D("6000000")) == D("750000") + D("175000")
    assert taxes.due_date("2026-11") == dt.date(2026, 12, 31)
    assert taxes.due_date("2026-12") == dt.date(2027, 1, 29)  # 31/01/2027 é domingo


def test_monthly_exemption():
    def sale(month: int, proceeds: str, cost: str) -> taxes.Sale:
        return taxes.Sale(uuid.uuid4(), dt.datetime(2026, month, 10, tzinfo=dt.UTC), "BTC", D("0.1"),
                          D(proceeds), D(cost), None)

    out = taxes.months([sale(3, "30000", "20000"), sale(4, "30000", "20000"), sale(4, "10000", "12000")])
    march, april = out
    assert (march.exempt, march.tax, march.due_date) == (True, D("0.00"), None)
    # Abril: R$ 40 mil vendidos → tributa o ganho (10 mil; a perda não abate) a 15%.
    assert (april.exempt, april.sales, april.gain, april.loss, april.tax) == (
        False, D("40000.00"), D("10000.00"), D("2000.00"), D("1500.00"))
    assert april.due_date == dt.date(2026, 5, 29)


async def test_portfolio_sales_and_not_sale(client, auth, monkeypatch):
    async def fake_prices(client_, symbols, session):
        return {"BTC": (D("100000"), D("500000"))}

    monkeypatch.setattr(pricing, "current_prices", fake_prices)
    ws = await _ws(client, auth)
    async with SessionLocal() as session:
        wallet = CryptoWallet(workspace_id=ws, chain="bitcoin", address="bc1qteste", created_at=dt.datetime.now(dt.UTC))
        session.add(wallet)
        await session.flush()
        base = {"wallet_id": wallet.id, "asset": "BTC", "price_symbol": "BTC"}
        session.add(CryptoMovement(**base, tx_hash="a", position=0, occurred_at=dt.datetime(2026, 1, 5, tzinfo=dt.UTC),
                                   direction="in", quantity=D("1"), price_usd=D("60000"), price_brl=D("300000")))
        out = CryptoMovement(**base, tx_hash="b", position=0, occurred_at=dt.datetime(2026, 6, 5, tzinfo=dt.UTC),
                             direction="out", quantity=D("0.2"), price_usd=D("80000"), price_brl=D("400000"),
                             counterparty="bc1qcorretora")
        session.add(out)
        await session.commit()
        out_id = out.id

    pf = (await client.get(f"{API}/crypto/portfolio", headers=auth)).json()
    [june] = pf["tax_months"]
    # Vendeu 0,2 BTC por R$ 80 mil; custo médio R$ 60 mil → ganho R$ 20 mil, 15% = R$ 3 mil.
    assert (june["month"], june["sales"], june["gain"], june["exempt"], june["tax"]) == (
        "2026-06", "80000.00", "20000.00", False, "3000.00")
    assert june["due_date"] == "2026-07-31"
    [s] = (await client.get(f"{API}/crypto/sales", params={"month": "2026-06"}, headers=auth)).json()
    assert (s["proceeds"], s["cost"], s["gain"]) == ("80000.00", "60000.00", "20000.00")
    assert (s["sale_price_brl"], s["cost_price_brl"], s["informed"]) == ("400000.00", "300000.00", False)
    [btc] = pf["realized"]
    assert (btc["asset"], btc["quantity"], btc["average_sale_brl"], btc["average_cost_brl"], btc["gain_brl"]) == (
        "BTC", "0.2", "400000.00", "300000.00", "20000.00")

    # Vendeu de verdade por R$ 90 mil (o mercado do dia dizia R$ 80 mil): vale o informado.
    resp = await client.put(f"{API}/crypto/sales/{out_id}/proceeds", json={"proceeds_brl": "90000"}, headers=auth)
    assert resp.status_code == 204, resp.text
    pf = (await client.get(f"{API}/crypto/portfolio", headers=auth)).json()
    assert pf["realized"][0]["average_sale_brl"] == "450000.00" and pf["realized"][0]["gain_brl"] == "30000.00"
    period = (await client.get(f"{API}/crypto/portfolio", params={"date_from": "2026-01-01", "date_to": "2026-12-31"},
                               headers=auth)).json()["period"]["assets"][0]
    # Comprou a R$ 300 mil/BTC e vendeu (informado) a R$ 450 mil/BTC: diferença de R$ 150 mil (+50%).
    assert (period["average_brl"], period["sold_average_brl"], period["difference_brl"], period["difference_pct"]) == (
        "300000.00", "450000.00", "150000.00", "0.5000")
    # Total: vendeu 0,2 BTC por R$ 90 mil; custavam R$ 60 mil → R$ 30 mil de lucro.
    assert (period["sold_brl"], period["sold_cost_brl"], period["profit_brl"]) == ("90000.00", "60000.00", "30000.00")
    assert pf["tax_months"][0]["gain"] == "30000.00"
    # Vazio volta para o valor de mercado.
    await client.put(f"{API}/crypto/sales/{out_id}/proceeds", json={"proceeds_brl": None}, headers=auth)
    pf = (await client.get(f"{API}/crypto/portfolio", headers=auth)).json()
    assert pf["realized"][0]["gain_brl"] == "20000.00"

    report = (await client.get(f"{API}/tax-report", params={"year": 2026}, headers=auth)).json()
    assert report["crypto_tax_total"] == "3000.00"

    # Era só envio para a própria conta na corretora.
    resp = await client.put(f"{API}/crypto/movements/{out_id}/not-sale", json={"not_sale": True}, headers=auth)
    assert resp.status_code == 204, resp.text
    pf = (await client.get(f"{API}/crypto/portfolio", headers=auth)).json()
    assert pf["tax_months"] == []
