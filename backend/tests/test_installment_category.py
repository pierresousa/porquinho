"""Compra parcelada: as parcelas seguintes mantêm a categoria já dada à compra."""

import datetime as dt
from decimal import Decimal

from app.modules.categorization import installments
from tests.test_categorization import API, _setup


def test_series_key_ignores_installment_text():
    key = installments.series_key
    assert key("MAGALU PARC 02/10") == key("MAGALU PARC 03/10") == "magalu"
    assert key("Loja X - Parcela 8/12") == key("Loja X - Parcela 9/12")
    assert key("LOJA X 03/12") == key("LOJA X 04/12")
    assert key("Netshoes*Netshoes 02 de 05") == key("NETSHOES*NETSHOES 03 DE 05")
    assert key("MAGALU PARC 02/10") != key("AMAZON PARC 02/10")


def test_same_series_needs_same_total_and_amount():
    same = installments.same_series
    assert same("LOJA 02/10", Decimal("-99.90"), 10, "LOJA 01/10", Decimal("-99.93"), 10)  # arredondamento
    assert not same("LOJA 02/10", Decimal("-99.90"), 10, "LOJA 01/12", Decimal("-99.90"), 12)
    assert not same("LOJA 02/10", Decimal("-99.90"), 10, "LOJA 01/10", Decimal("-150.00"), 10)


def test_plausible_dates():
    may, jun = dt.date(2026, 5, 10), dt.date(2026, 6, 9)
    assert installments._plausible(jun, 2, may, 1)  # um mês depois
    assert installments._plausible(may, 2, may, 1)  # banco usa a data da compra em todas
    assert not installments._plausible(dt.date(2027, 5, 10), 2, may, 1)  # outra compra igual, um ano depois


async def _tx(client, auth, acc, description, no, total, day, category_id=None, amount="-120.00"):
    r = await client.post(f"{API}/transactions", headers=auth, json={
        "account_id": acc, "date": day, "description": description, "amount": amount, "kind": "expense",
        "category_id": category_id, "installment_no": no, "installment_total": total})
    assert r.status_code == 201, r.text
    return r.json()


async def test_next_installment_keeps_category_and_follows_changes(client, auth):
    acc, cat = await _setup(client, auth)
    first = await _tx(client, auth, acc, "MAGAZINE LUIZA PARC 01/03", 1, 3, "2026-10-05", cat["Moradia"])
    second = await _tx(client, auth, acc, "MAGAZINE LUIZA PARC 02/03", 2, 3, "2026-11-05")
    assert second["category"]["id"] == first["category"]["id"]
    assert second["categorization_source"] == "installment"

    # Outra compra na mesma loja, com outro valor: não herda.
    other = await _tx(client, auth, acc, "MAGAZINE LUIZA PARC 02/03", 2, 3, "2026-11-05", amount="-35.00")
    assert other["category"] is None

    # A pessoa muda a categoria da 1ª parcela: a 2ª acompanha.
    r = await client.patch(f"{API}/transactions/{first['id']}", headers=auth, json={"category_id": cat["Compras"]})
    assert r.status_code == 200, r.text
    got = (await client.get(f"{API}/transactions/{second['id']}", headers=auth)).json()
    assert got["category"]["id"] == cat["Compras"]
    # ...mas a outra compra continua sem categoria.
    assert (await client.get(f"{API}/transactions/{other['id']}", headers=auth)).json()["category"] is None


async def test_manual_choice_on_one_installment_is_kept(client, auth):
    acc, cat = await _setup(client, auth)
    first = await _tx(client, auth, acc, "LOJA X 01/02", 1, 2, "2026-10-05", cat["Compras"])
    second = await _tx(client, auth, acc, "LOJA X 02/02", 2, 2, "2026-11-05", cat["Presentes e doações"])
    await client.patch(f"{API}/transactions/{first['id']}", headers=auth, json={"category_id": cat["Lazer"]})
    got = (await client.get(f"{API}/transactions/{second['id']}", headers=auth)).json()
    assert got["category"]["id"] == cat["Presentes e doações"]


async def test_import_keeps_category_of_previous_installment(client, auth):
    acc, cat = await _setup(client, auth)
    await _tx(client, auth, acc, "Loja X - Parcela 7/12", 7, 12, "2026-09-02", cat["Vestuário"], amount="-364.51")

    headers = {**auth, "Content-Type": "application/octet-stream"}
    csv = "date,title,amount\n2026-10-02,Loja X - Parcela 8/12,364.51\n2026-10-31,Dl *Uberrides,\"12,55\"\n"
    preview = (await client.post(f"{API}/imports/preview", params={"account_id": acc},
                                 content=csv.encode(), headers=headers)).json()
    parcel = next(i for i in preview["items"] if i["installment_no"] == 8)
    assert parcel["category_id"] == cat["Vestuário"]
    assert parcel["suggestion_source"] == "installment"

    payload = {k: preview[k] for k in ("account_id", "institution", "statement_kind", "file_format",
                                       "file_sha256", "period_start", "period_end")}
    payload["items"] = [{k: v for k, v in i.items() if k != "status"} for i in preview["items"]]
    r = await client.post(f"{API}/imports/commit", json=payload, headers=auth)
    assert r.status_code in (200, 201), r.text
    page = (await client.get(f"{API}/transactions?account_id={acc}", headers=auth)).json()
    imported = next(t for t in page["items"] if t["installment_no"] == 8)
    assert imported["category"]["id"] == cat["Vestuário"]
    assert imported["categorization_source"] == "installment"


async def test_multi_month_import_fills_later_installments(client, auth):
    """Extrato de vários meses: a pessoa categoriza só a 1ª parcela na revisão; as outras herdam."""
    acc, cat = await _setup(client, auth)
    headers = {**auth, "Content-Type": "application/octet-stream"}
    csv = ("date,title,amount\n"
           "2026-08-02,Loja Y - Parcela 1/3,\"50,00\"\n"
           "2026-09-02,Loja Y - Parcela 2/3,\"50,00\"\n"
           "2026-10-02,Loja Y - Parcela 3/3,\"50,00\"\n")
    preview = (await client.post(f"{API}/imports/preview", params={"account_id": acc},
                                 content=csv.encode(), headers=headers)).json()
    items = [{k: v for k, v in i.items() if k != "status"} for i in preview["items"]]
    for i in items:
        i["category_id"] = cat["Pets"] if i["installment_no"] == 1 else None
    payload = {k: preview[k] for k in ("account_id", "institution", "statement_kind", "file_format",
                                       "file_sha256", "period_start", "period_end")}
    payload["items"] = items
    r = await client.post(f"{API}/imports/commit", json=payload, headers=auth)
    assert r.status_code in (200, 201), r.text
    page = (await client.get(f"{API}/transactions?account_id={acc}", headers=auth)).json()
    assert sorted((t["installment_no"], t["category"]["id"] if t["category"] else None)
                  for t in page["items"]) == [(1, cat["Pets"]), (2, cat["Pets"]), (3, cat["Pets"])]
