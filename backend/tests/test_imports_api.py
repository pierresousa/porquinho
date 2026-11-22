from decimal import Decimal

from app.modules.imports.service import MAX_UPLOAD_BYTES
from tests.test_parsers import NUBANK_CARD_CSV, NUBANK_CHECKING_CSV

API = "/api/v1"


async def _account(client, auth, type_="checking", institution="nubank"):
    resp = await client.post(
        f"{API}/accounts", json={"name": "Conta", "type": type_, "institution": institution}, headers=auth
    )
    return resp.json()["id"]


async def _preview(client, auth, account_id, content: bytes, password: str | None = None):
    headers = {**auth, "Content-Type": "application/octet-stream"}
    if password:
        headers["X-File-Password"] = password
    return await client.post(
        f"{API}/imports/preview", params={"account_id": account_id}, content=content, headers=headers
    )


def _commit_payload(preview: dict, only_new: bool = True) -> dict:
    items = [
        {k: v for k, v in item.items() if k != "status"}
        for item in preview["items"]
        if not only_new or item["status"] == "new"
    ]
    return {
        "account_id": preview["account_id"],
        "institution": preview["institution"],
        "statement_kind": preview["statement_kind"],
        "file_format": preview["file_format"],
        "file_sha256": preview["file_sha256"],
        "period_start": preview["period_start"],
        "period_end": preview["period_end"],
        "items": items,
    }


async def test_preview_commit_dedup_and_revert(client, auth):
    account = await _account(client, auth)

    resp = await _preview(client, auth, account, NUBANK_CHECKING_CSV.encode())
    assert resp.status_code == 200, resp.text
    preview = resp.json()
    assert preview["institution"] == "nubank" and preview["statement_kind"] == "checking"
    assert preview["counts"] == {"total": 5, "new": 5, "duplicate": 0, "possible_duplicate": 0}
    kinds = [i["kind"] for i in preview["items"]]
    assert kinds[0] == "transfer"  # Pix para a própria titular (Ana Souza)

    # Preview não grava nada.
    assert (await client.get(f"{API}/transactions", headers=auth)).json()["total"] == 0

    commit = await client.post(f"{API}/imports/commit", json=_commit_payload(preview), headers=auth)
    assert commit.status_code == 201, commit.text
    assert commit.json()["imported"] == 5
    listed = (await client.get(f"{API}/transactions", headers=auth)).json()
    assert listed["total"] == 5
    assert Decimal(listed["totals"]["income"]) == Decimal("810.50")
    assert Decimal(listed["totals"]["expense"]) == Decimal("45.00")  # transferências/fatura fora

    # Reimportar o mesmo arquivo: tudo duplicado + aviso.
    again = (await _preview(client, auth, account, NUBANK_CHECKING_CSV.encode())).json()
    assert again["counts"]["duplicate"] == 5
    assert any("já foi importado" in w for w in again["warnings"])

    # Commit repetido ignora os que já existem.
    repeat = await client.post(
        f"{API}/imports/commit", json=_commit_payload(again, only_new=False), headers=auth
    )
    assert repeat.json() == {**repeat.json(), "imported": 0, "skipped": 5}

    history = (await client.get(f"{API}/imports", headers=auth)).json()
    assert len(history) == 2
    first_batch = history[-1]
    assert first_batch["rows_imported"] == 5

    reverted = await client.delete(f"{API}/imports/{first_batch['id']}", headers=auth)
    assert reverted.json() == {"removed": 5}
    assert (await client.get(f"{API}/transactions", headers=auth)).json()["total"] == 0
    assert (await client.delete(f"{API}/imports/{first_batch['id']}", headers=auth)).status_code == 409

    # Depois de desfazer, pode importar de novo.
    fresh = (await _preview(client, auth, account, NUBANK_CHECKING_CSV.encode())).json()
    assert fresh["counts"]["new"] == 5


async def test_preview_flags_manual_possible_duplicates(client, auth):
    account = await _account(client, auth, type_="credit_card")
    await client.post(
        f"{API}/transactions",
        json={"account_id": account, "date": "2026-10-31", "description": "Uber à mão",
              "amount": "-12.55", "kind": "expense"},
        headers=auth,
    )
    preview = (await _preview(client, auth, account, NUBANK_CARD_CSV.encode())).json()
    statuses = [i["status"] for i in preview["items"]]
    # Só uma das duas compras de 12,55 do dia 31 casa com o lançamento manual.
    assert statuses.count("possible_duplicate") == 1
    assert preview["warnings"] == []


async def test_preview_warns_on_account_mismatch(client, auth):
    account = await _account(client, auth, type_="checking", institution="itau")
    preview = (await _preview(client, auth, account, NUBANK_CARD_CSV.encode())).json()
    assert len(preview["warnings"]) == 2  # é cartão e é Nubank


async def test_category_hints_become_system_categories(client, auth):
    account = await _account(client, auth, type_="credit_card")
    preview = (await _preview(client, auth, account, NUBANK_CARD_CSV.encode())).json()
    cats = {c["id"]: c["name"] for c in (await client.get(f"{API}/categories", headers=auth)).json()}
    uber = preview["items"][0]
    assert cats[uber["category_id"]] == "Transporte"

    resp = await client.post(f"{API}/imports/commit", json=_commit_payload(preview), headers=auth)
    assert resp.status_code == 201
    tx = (await client.get(f"{API}/transactions", params={"q": "Trip"}, headers=auth)).json()["items"][0]
    assert tx["category"]["name"] == "Transporte"
    assert tx["categorization_source"] == "keyword"


async def test_preview_errors(client, auth):
    account = await _account(client, auth)
    bad = await _preview(client, auth, account, b"a;b;c\n1;2;3\n")
    assert bad.status_code == 422
    assert "reconheci" in bad.json()["detail"]

    empty = await _preview(client, auth, account, b"")
    assert empty.status_code == 422

    huge = await _preview(client, auth, account, b"x" * (MAX_UPLOAD_BYTES + 1))
    assert huge.status_code == 413


async def test_commit_validates_items(client, auth):
    account = await _account(client, auth)
    preview = (await _preview(client, auth, account, NUBANK_CHECKING_CSV.encode())).json()
    payload = _commit_payload(preview)
    payload["items"][1]["amount"] = "45.00"  # despesa positiva
    resp = await client.post(f"{API}/imports/commit", json=payload, headers=auth)
    assert resp.status_code == 422
    assert "Lançamento 2" in resp.json()["detail"]


async def test_cannot_import_into_other_users_account(client, auth):
    from tests.conftest import register

    account = await _account(client, auth)
    client.cookies.clear()
    other = {"Authorization": f"Bearer {(await register(client, email='bia@porquinho.com.br')).json()['access_token']}"}
    resp = await _preview(client, other, account, NUBANK_CHECKING_CSV.encode())
    assert resp.status_code == 404
