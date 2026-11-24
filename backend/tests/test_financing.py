import datetime as dt
from decimal import Decimal

from app.modules.financing import engine
from app.modules.financing.engine import Extra, State
from app.modules.financing.sicoob import parse
from app.modules.imports.parsing.pdf import page_texts, with_pdf
from tests.pdf_util import SICOOB_LINES, text_pdf

API = "/api/v1"
D = Decimal
PDF = text_pdf(SICOOB_LINES)


# ------------------------------------------------------------------ cálculo


def test_price_without_index_pays_off_exactly():
    rows, end = engine.run(
        State(D("12000"), 12, dt.date(2026, 1, 10), 1), system="price", annual_rate=D("12"), monthly_fees=D("10")
    )
    assert len(rows) == 12 and end.balance == 0
    # parcela Price de 12.000 em 12x a 1% a.m. = 1.066,19 (+10 de taxa)
    assert rows[0].total == D("1076.19")
    assert rows[0].interest == D("120.00")
    assert rows[-1].due_date == dt.date(2026, 12, 10)


def test_sac_amortization_is_constant():
    rows, _ = engine.run(State(D("1200"), 12, dt.date(2026, 1, 31), 1), system="sac", annual_rate=D("12"))
    assert {r.amortization for r in rows} == {D("100.00")}
    assert rows[1].due_date == dt.date(2026, 2, 28)  # dia 31 vira o último dia do mês
    assert rows[0].total > rows[-1].total


def test_index_correction_is_paid_with_the_installment():
    rows, _ = engine.run(
        State(D("100000"), 120, dt.date(2026, 1, 10), 1), system="price", annual_rate=D("12"),
        index_monthly_pct=D("0.1"), until=dt.date(2026, 1, 31),
    )
    r = rows[0]
    assert r.correction == D("100.00")
    assert r.interest == D("1001.00")  # juros sobre o saldo corrigido
    assert r.balance_after == D("100000") - r.amortization


def test_extra_amortization_reduces_term_or_payment():
    start = State(D("100000"), 120, dt.date(2026, 1, 10), 1)
    base, _ = engine.run(start, system="price", annual_rate=D("12"))
    term, _ = engine.run(start, system="price", annual_rate=D("12"), extras=[Extra(dt.date(2026, 1, 1), D("20000"))])
    pay, _ = engine.run(
        start, system="price", annual_rate=D("12"), extras=[Extra(dt.date(2026, 1, 1), D("20000"), "payment")]
    )
    inst = lambda rows: [r for r in rows if r.kind == "installment"]  # noqa: E731
    assert len(inst(term)) < len(inst(base)) == len(inst(pay)) == 120
    assert abs(inst(term)[0].total - inst(base)[0].total) < D("1")  # mesma parcela, prazo menor
    assert inst(pay)[0].total < inst(base)[0].total * D("0.81")


# ------------------------------------------------------------------ leitura


def test_parse_sicoob_statement():
    f = with_pdf(PDF, None, lambda pdf: parse(page_texts(pdf)))
    assert (f.lender, f.system, f.index_name) == ("Sicoob", "price", "TR")
    assert f.principal == D("100000.00") and f.annual_rate == D("12") and f.term_months == 120
    assert f.signed_on == dt.date(2026, 1, 5) and f.first_due == dt.date(2026, 2, 10)
    inst = [e for e in f.entries if e.kind == "installment"]
    assert [e.number for e in inst] == [1, 2, 3]
    assert inst[1].paid_on == dt.date(2026, 3, 12) and inst[1].total == D("1610.13")
    assert inst[0].insurance == D("50.00") and inst[0].fees == D("25.00")
    assert inst[2].term == 112 and inst[0].index_factor == D("1.001000")
    (extra,) = [e for e in f.entries if e.kind == "extra"]
    assert extra.total == D("5000.00") and extra.balance_after == D("93928.25")
    assert extra.extra_mode == "term" and extra.installments_reduced == 8


async def test_statement_import_points_to_financing(client, auth):
    acc = (await client.post(f"{API}/accounts", json={"name": "C", "type": "checking"}, headers=auth)).json()["id"]
    resp = await client.post(
        f"{API}/imports/preview", params={"account_id": acc}, content=PDF,
        headers={**auth, "Content-Type": "application/octet-stream"},
    )
    assert resp.status_code == 422
    assert "Financiamentos" in resp.json()["detail"]


# --------------------------------------------------------------------- API


async def _preview(client, auth, content=PDF):
    return await client.post(
        f"{API}/financings/import/preview", content=content,
        headers={**auth, "Content-Type": "application/octet-stream"},
    )


async def test_import_flow_is_idempotent(client, auth):
    resp = await _preview(client, auth)
    assert resp.status_code == 200, resp.text
    preview = resp.json()
    assert preview["installments_found"] == 3 and preview["paid_found"] == 3 and preview["extras_found"] == 1
    assert preview["current_balance"] == "93424.33"
    assert preview["monthly_fees"] == "75.00"
    assert D(preview["index_monthly_pct"]) == D("0.1000")
    assert preview["match_id"] is None

    payload = {
        "name": "Apartamento",
        "index_monthly_pct": preview["index_monthly_pct"],
        "monthly_fees": preview["monthly_fees"],
        "contract": preview["contract"],
    }
    first = await client.post(f"{API}/financings/import", json=payload, headers=auth)
    assert first.status_code == 201, first.text
    assert first.json()["created"] and first.json()["entries_added"] == 4
    fid = first.json()["financing_id"]

    again = (await _preview(client, auth)).json()
    assert again["match_id"] == fid
    second = await client.post(f"{API}/financings/import", json={**payload, "financing_id": fid}, headers=auth)
    assert second.json() == {"financing_id": fid, "created": False, "entries_added": 0, "entries_updated": 0}

    detail = (await client.get(f"{API}/financings/{fid}", headers=auth)).json()
    assert detail["source"] == "import" and detail["last_statement_date"] == "2026-04-10"
    assert detail["paid_installments"] >= 3
    assert detail["remaining_installments"] + detail["paid_installments"] == 112
    assert [r["status"] for r in detail["history"][:4]] == ["paid"] * 4
    assert detail["projection"][-1]["balance_after"] == "0.00"
    assert D(detail["current_balance"]) < D("93424.33")  # meses depois do extrato são estimados
    assert detail["balance_estimated"] is True

    listing = (await client.get(f"{API}/financings", headers=auth)).json()
    assert [f["name"] for f in listing] == ["Apartamento"]


async def test_preview_rejects_other_pdfs(client, auth):
    resp = await _preview(client, auth, text_pdf(["Extrato qualquer", "Saldo 10,00"]))
    assert resp.status_code == 422
    assert "financiamento" in resp.json()["detail"]


async def test_manual_financing_extras_and_simulation(client, auth):
    first_due = engine.add_months(dt.date.today().replace(day=1), 1).replace(day=15)
    resp = await client.post(
        f"{API}/financings",
        json={"name": "Carro", "lender": "Banco X", "system": "price", "principal": "30000.00",
              "annual_rate": "18", "term_months": 48, "first_due": first_due.isoformat(), "monthly_fees": "0"},
        headers=auth,
    )
    assert resp.status_code == 201, resp.text
    car = resp.json()
    assert car["paid_installments"] == 0 and car["remaining_installments"] == 48
    assert car["current_balance"] == "30000.00" and car["next_due"] == first_due.isoformat()
    assert len(car["projection"]) == 48

    sim = await client.post(f"{API}/financings/{car['id']}/simulate-extra", json={"amount": "5000"}, headers=auth)
    assert sim.status_code == 200, sim.text
    s = sim.json()
    assert s["months_saved"] > 0 and D(s["interest_saved"]) > 0

    too_much = await client.post(f"{API}/financings/{car['id']}/simulate-extra", json={"amount": "40000"}, headers=auth)
    assert too_much.status_code == 422

    added = await client.post(
        f"{API}/financings/{car['id']}/extras", json={"date": dt.date.today().isoformat(), "amount": "5000"},
        headers=auth,
    )
    assert added.status_code == 201, added.text
    with_extra = added.json()
    extra_rows = [r for r in with_extra["history"] if r["kind"] == "extra"]
    assert len(extra_rows) == 1 and extra_rows[0]["removable"] and extra_rows[0]["status"] == "paid"
    assert with_extra["current_balance"] == "25000.00"
    assert sum(1 for r in with_extra["projection"] if r["kind"] == "installment") == 48 - s["months_saved"]

    removed = await client.delete(f"{API}/financings/{car['id']}/entries/{extra_rows[0]['entry_id']}", headers=auth)
    assert removed.status_code == 200
    assert sum(1 for r in removed.json()["projection"] if r["kind"] == "installment") == 48

    patched = await client.patch(f"{API}/financings/{car['id']}", json={"monthly_fees": "50"}, headers=auth)
    assert D(patched.json()["next_payment"]) == D(car["next_payment"]) + 50

    assert (await client.delete(f"{API}/financings/{car['id']}", headers=auth)).status_code == 204
    assert (await client.get(f"{API}/financings/{car['id']}", headers=auth)).status_code == 404


CAIXA_TEXT = """Demonstrativo de Evolução - Habitação
DADOS DO CLIENTE / DADOS DO IMÓVEL DATA GERAÇÃO: 23/11/2026 EXTRATO DE EVOLUÇÃO DO SALDO
Contrato 000000000000-0 Saldo Devedor Teórico em 01/11/26
Nome FULANO DE TAL Valor R$ 100.000,00
Juros/Correção do Mês R$ 612,50
Indexador do Saldo TR
Prazo do Financiamento 360 meses Saldo Anterior R$ 0,00
Prazo Remanescente 160 meses Correção Mês R$ 0,00
Taxa de Juros Contratual Nominal 7,72% Utilização Mês R$ 0,00
Taxa de Juros Nominal com Relacionamento 7,35% Saldo Atual R$ 0,00
Sistema de Amortização TP
01/11/2026 03/11/2026 10 310 1.000,41 22,39 25,00 0,00 0,00 0 / 0,00 0,00 1.047,80 1.047,82 -0,02
01/10/2026 01/10/2026 9 310 998,80 22,39 25,00 0,00 0,00 0 / 0,00 0,00 1.046,19 1.046,21 -0,02
01/12/2026 11 1.0 1.001,62 22,40 25,00 0,00 0,00 11 / 0,00 0,00 1.049,02
"""


def test_parse_caixa_statement():
    from app.modules.financing import parsers

    f = parsers.parse([CAIXA_TEXT])
    assert (f.lender, f.system, f.index_name, f.term_months) == ("Caixa", "price", "TR", 360)
    assert f.annual_rate == D("7.35")  # taxa com relacionamento, a efetivamente cobrada
    oct_, nov = f.entries
    assert (oct_.number, nov.number) == (199, 200)  # 360 − 160 pagas
    assert nov.balance_after == D("100000.00") and nov.paid_amount == D("1047.82")
    assert nov.insurance == D("22.39") and nov.fees == D("25.00")
    assert nov.amortization + nov.interest == D("1000.41")
    assert oct_.balance_after == nov.balance_after + nov.amortization
    assert f.first_due == dt.date(2010, 4, 1) and f.principal > D("100000") and f.warnings


async def test_caixa_import_matches_on_reimport(client, auth):
    pdf = text_pdf(CAIXA_TEXT.splitlines())
    preview = (await _preview(client, auth, pdf)).json()
    assert preview["contract"]["lender"] == "Caixa" and preview["warnings"]
    assert preview["monthly_fees"] == "47.39" and preview["installments_found"] == 2
    payload = {"name": "Apartamento Caixa", "index_monthly_pct": "0", "monthly_fees": preview["monthly_fees"],
               "contract": preview["contract"]}
    fid = (await client.post(f"{API}/financings/import", json=payload, headers=auth)).json()["financing_id"]
    detail = (await client.get(f"{API}/financings/{fid}", headers=auth)).json()
    assert detail["remaining_installments"] + detail["paid_installments"] == 360
    assert (await _preview(client, auth, pdf)).json()["match_id"] == fid
