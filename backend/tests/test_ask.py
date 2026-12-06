import datetime as dt

from app.modules.ask.parser import parse
from tests.test_planning_reports import _account, _cats, _tx

API = "/api/v1"
TODAY = dt.date(2026, 11, 29)


def test_parser_periods_and_intents():
    q = parse("quanto gastei com iFood em 2026?", TODAY)
    assert (q.intent, q.direction, q.subject, q.period.start, q.period.end) == (
        "total", "expense", "ifood", dt.date(2026, 1, 1), TODAY)
    q = parse("Qual mês mais gastei com carro?", TODAY)
    assert (q.intent, q.subject, q.period.default) == ("month_max", "carro", True)
    q = parse("quantas vezes pedi Uber nos últimos 3 meses", TODAY)
    assert (q.intent, q.subject, q.period.start) == ("count", "uber", dt.date(2026, 9, 1))
    q = parse("quanto ganhei de PLR este ano", TODAY)
    assert (q.direction, q.subject) == ("income", "plr")
    q = parse("quanto gastei de janeiro a março de 2026 com farmácia", TODAY)
    assert (q.subject, q.period.start, q.period.end, q.period.label) == (
        "farmacia", dt.date(2026, 1, 1), dt.date(2026, 3, 31), "janeiro a março de 2026")
    q = parse("quanto gastei no mercado mês passado", TODAY)
    assert (q.period.start, q.period.end) == (dt.date(2026, 10, 1), dt.date(2026, 10, 31))
    assert parse("quais lojas mais gastei este ano", TODAY).by_merchant is True
    assert parse("qual foi minha maior compra em 2025", TODAY).intent == "largest"
    assert parse("quanto sobrou em março", TODAY).intent == "net"
    assert parse("quanto gastei com #Viagem Praia", TODAY).tag == "viagem praia"
    assert parse("bom dia", TODAY).recognized is False


async def _ask(client, auth, question: str) -> dict:
    resp = await client.get(f"{API}/ask", params={"q": question}, headers=auth)
    assert resp.status_code == 200, resp.text
    return resp.json()


async def test_answers_with_workspace_data(client, auth):
    acc = await _account(client, auth)
    cats = await _cats(client, auth)
    year = dt.date.today().year
    jan, feb = dt.date(year, 1, 10), dt.date(year, 2, 10)
    await _tx(client, auth, acc, jan, "-50.00", "expense", "IFOOD *RESTAURANTE A", category_id=cats["Restaurantes e delivery"])
    await _tx(client, auth, acc, feb, "-70.00", "expense", "iFood *Pizzaria", category_id=cats["Restaurantes e delivery"])
    await _tx(client, auth, acc, feb, "-200.00", "expense", "Posto Shell", category_id=cats["Transporte"])
    await _tx(client, auth, acc, jan, "-90.00", "expense", "Auto Peças", category_id=cats["Transporte"])
    await _tx(client, auth, acc, jan, "-300.00", "expense", "UBER *TRIP", category_id=cats["Transporte"])
    await _tx(client, auth, acc, jan, "5000.00", "income", "Salário", category_id=cats["Salário"])

    data = await _ask(client, auth, f"Quanto gastei com iFood em {year}?")
    assert "R$ 120,00" in data["answer"] and "2 lançamentos" in data["answer"]
    assert "Empresa iFood" in data["interpretation"]

    # Carro não é o mesmo que Transporte: o Uber (R$ 300 em janeiro) não entra.
    data = await _ask(client, auth, f"Qual mês mais gastei com carro em {year}?")
    assert data["interpretation"][1].startswith("Carro")
    assert f"fevereiro de {year}" in data["answer"] and "R$ 200,00" in data["answer"]
    data = await _ask(client, auth, f"quanto gastei com gasolina em {year}")
    assert "R$ 200,00" in data["answer"]
    data = await _ask(client, auth, f"quanto gastei com transporte em {year}")
    assert "R$ 590,00" in data["answer"]

    # Categoria criada pela pessoa ("Despesas com carro") também entra em "carro", inteira.
    custom = await client.post(f"{API}/categories", json={"name": "Despesas com carro", "kind": "expense"},
                               headers=auth)
    assert custom.status_code == 201, custom.text
    await _tx(client, auth, acc, feb, "-100.00", "expense", "Revisão concessionária", category_id=custom.json()["id"])
    data = await _ask(client, auth, f"quanto gastei com carro em {year}")
    assert "R$ 390,00" in data["answer"] and "Categoria Despesas com carro" in data["interpretation"]

    data = await _ask(client, auth, f"onde mais gastei em {year}")
    assert data["details"][0]["label"] == "Transporte" and data["details"][0]["value"] == "590.00"

    data = await _ask(client, auth, f"quanto sobrou em janeiro de {year}")
    assert "R$ 4.560,00" in data["answer"]

    data = await _ask(client, auth, f"qual foi minha maior compra em {year}")
    assert "UBER *TRIP" in data["answer"]

    data = await _ask(client, auth, f"quanto ganhei de salário em {year}")
    assert "R$ 5.000,00" in data["answer"]

    assert (await _ask(client, auth, "bom dia"))["understood"] is False


def test_parser_more_dates_and_slang():
    q = parse("quanto torrei com ifd no 1º trimestre", TODAY)
    assert (q.subject, q.period.start, q.period.end) == ("ifd", dt.date(2026, 1, 1), dt.date(2026, 3, 31))
    q = parse("quanto gastei no trimestre passado", TODAY)
    assert (q.period.start, q.period.end) == (dt.date(2026, 7, 1), dt.date(2026, 9, 30))
    q = parse("gastos com mercado livre no segundo semestre de 2025", TODAY)
    assert (q.subject, q.period.start, q.period.end) == ("mercado livre", dt.date(2025, 7, 1), dt.date(2025, 12, 31))
    q = parse("quanto gastei de 01/03 a 15/03", TODAY)
    assert (q.period.start, q.period.end) == (dt.date(2026, 3, 1), dt.date(2026, 3, 15))
    assert parse("quanto gastei em 10/2026", TODAY).period.end == dt.date(2026, 10, 31)
    assert parse("quanto gastei dia 15 de março", TODAY).period.start == dt.date(2026, 3, 15)
    q = parse("quantas corridas de uber desde março", TODAY)
    assert (q.intent, q.subject, q.period.start) == ("count", "uber", dt.date(2026, 3, 1))
    assert parse("quanto gastei na 99 em 2026", TODAY).subject == "99"
    assert parse("quanto gastei com i food", TODAY).subject == "ifood"
    q = parse("quanto caiu de salário este trimestre", TODAY)
    assert (q.direction, q.period.start) == ("income", dt.date(2026, 10, 1))


def test_brands_match_statement_descriptors():
    from app.modules.ask.fuzzy import close_brand, raw_norm, text_matches

    descs = ["IFD*62667039 RESTAURANTE", "IFD*iFoodOsascoBR", "99*SAO PAULOBR", "DL *UberRidesS", "Uber *Trip Help.U",
             "MERCADOLIVRE*LOJA", "AMAZON BRSAO P", "NETFLIX.COM", "Supermercado 99 Preços"]

    def hits(subject):
        b = close_brand(subject)
        return [d for d in descs if (b.matches(raw_norm(d)) if b else text_matches(subject, d))]

    assert hits("ifood") == hits("ifd") == hits("ifod") == ["IFD*62667039 RESTAURANTE", "IFD*iFoodOsascoBR"]
    assert hits("99") == ["99*SAO PAULOBR"]  # "Supermercado 99 Preços" não é a 99
    assert hits("uber") == ["DL *UberRidesS", "Uber *Trip Help.U"]
    assert hits("mercado livre") == ["MERCADOLIVRE*LOJA"]
    assert hits("netflx") == ["NETFLIX.COM"]


async def test_answers_with_brands(client, auth):
    acc = await _account(client, auth)
    year = dt.date.today().year
    day = dt.date(year, 1, 10)
    await _tx(client, auth, acc, day, "-43.97", "expense", "IFD*62667039 RESTAURANTE")
    await _tx(client, auth, acc, day, "-7.95", "expense", "IFD*iFoodOsascoBR")
    await _tx(client, auth, acc, day, "-14.20", "expense", "99*SAO PAULOBR")
    await _tx(client, auth, acc, day, "-30.00", "expense", "Supermercado 99 Preços")

    data = await _ask(client, auth, f"quanto gastei com ifood em {year}")
    assert "R$ 51,92" in data["answer"] and "Empresa iFood" in data["interpretation"]
    data = await _ask(client, auth, f"quantas corridas na 99 em {year}")
    assert data["answer"].startswith("1 vez") and "R$ 14,20" in data["answer"]


async def test_feedback_is_anonymous_and_without_numbers(client, auth):
    import os

    resp = await client.post(f"{API}/ask/feedback", headers=auth, json={
        "kind": "not_understood", "question": "quanto paguei de juros no cartão 1234 em 03/2026? ana@x.com",
        "interpretation": [], "comment": None})
    assert resp.status_code == 204, resp.text
    await client.post(f"{API}/ask/feedback", headers=auth, json={
        "kind": "wrong_answer", "question": "quanto gastei com carro", "interpretation": ["Total gasto", "Carro"],
        "comment": "esperava R$ 1.500,00 com o seguro"})

    assert (await client.get(f"{API}/ask/internal/feedback")).status_code == 404
    rows = (await client.get(f"{API}/ask/internal/feedback",
                             headers={"X-Cron-Secret": os.environ["CRON_SECRET"]})).json()
    by_kind = {r["kind"]: r for r in rows}
    assert by_kind["not_understood"]["question"] == "quanto paguei de juros no cartão # em #/#? [e-mail]"
    assert by_kind["wrong_answer"]["interpretation"] == "Total gasto | Carro"
    assert by_kind["wrong_answer"]["comment"] == "esperava R$ # com o seguro"
    assert "user" not in str(rows) and "workspace" not in str(rows)
