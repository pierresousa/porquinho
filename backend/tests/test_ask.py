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
    await _tx(client, auth, acc, jan, "5000.00", "income", "Salário", category_id=cats["Salário"])

    data = await _ask(client, auth, f"Quanto gastei com iFood em {year}?")
    assert "R$ 120,00" in data["answer"] and "2 lançamentos" in data["answer"]
    assert any("ifood" in c for c in data["interpretation"])

    data = await _ask(client, auth, f"Qual mês mais gastei com carro em {year}?")
    assert "Transporte" in data["interpretation"][1]
    assert f"fevereiro de {year}" in data["answer"] and "R$ 200,00" in data["answer"]

    data = await _ask(client, auth, f"onde mais gastei em {year}")
    assert data["details"][0]["label"] == "Transporte" and data["details"][0]["value"] == "290.00"

    data = await _ask(client, auth, f"quanto sobrou em janeiro de {year}")
    assert "R$ 4.860,00" in data["answer"]

    data = await _ask(client, auth, f"qual foi minha maior compra em {year}")
    assert "Posto Shell" in data["answer"]

    data = await _ask(client, auth, f"quanto ganhei de salário em {year}")
    assert "R$ 5.000,00" in data["answer"]

    assert (await _ask(client, auth, "bom dia"))["understood"] is False
