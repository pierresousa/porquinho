import uuid
from decimal import Decimal

from app.modules.categorization.engine import RuleBook
from app.modules.categorization.models import CategorizationRule
from app.modules.categorization.normalizer import merchant_key, similarity
from tests.test_parsers import NUBANK_CARD_CSV

API = "/api/v1"


# ------------------------------------------------------------- unidade


def test_merchant_key_strips_noise():
    assert merchant_key("Uber Uber *Trip Help.U") == "uber trip help"
    assert merchant_key("Dl *Uberrides") == "uberrides"
    assert merchant_key("JIM.COM 62599864 MATEUS") == "jim mateus"
    assert merchant_key("PIX ENVIADO · ESMAEL RODRIGUES SILVA") == "esmael rodrigues silva"
    assert merchant_key("Loja X - Parcela 8/12") == merchant_key("Loja X - Parcela 9/12")
    assert merchant_key("Pix enviado") == ""


def test_similarity():
    assert similarity("uberridess", "uberrides") > 0.7
    assert similarity("netflix", "spotify") < 0.2


def _rule(match_type, pattern, category, confidence="0.700", kind="expense"):
    return CategorizationRule(
        id=uuid.uuid4(),
        workspace_id=uuid.uuid4(),
        match_type=match_type,
        category_kind=kind,
        pattern=pattern,
        category_id=category,
        confirmations=1,
        corrections=0,
        hits=0,
        confidence=Decimal(confidence),
    )


def test_engine_priority():
    transporte, lazer, salario = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    book = RuleBook(
        [
            _rule("exact", "uber trip help", transporte),
            _rule("contains", "uber", lazer),
            _rule("exact", "uberrides", transporte),
            _rule("exact", "uber trip help", salario, kind="income"),
        ]
    )
    exact = book.suggest("Uber Uber *Trip Help.U", "expense")
    assert (exact.category_id, exact.source) == (transporte, "rule_exact")
    # Ganho e despesa têm regras separadas.
    assert book.suggest("Uber Uber *Trip Help.U", "income").category_id == salario
    contains = book.suggest("Uber Eats", "expense")
    assert (contains.category_id, contains.source) == (lazer, "rule_contains")
    similar = book.suggest("DL *UberRidesS", "refund")  # estorno usa categorias de despesa
    assert similar.source in {"rule_contains", "similarity"}
    # Transferências não recebem categoria.
    assert book.suggest("Uber Uber *Trip Help.U", "transfer") is None
    # Regra de categoria arquivada é ignorada.
    archived = RuleBook([_rule("exact", "netflix", lazer)], inactive_category_ids={lazer})
    assert archived.suggest("Netflix", "expense") is None


# ------------------------------------------------------------------ API


async def _setup(client, auth):
    acc = (
        await client.post(
            f"{API}/accounts", json={"name": "Cartão", "type": "credit_card", "institution": "nubank"},
            headers=auth,
        )
    ).json()["id"]
    cats = (await client.get(f"{API}/categories", headers=auth)).json()
    by_name = {c["name"]: c["id"] for c in cats}
    return acc, by_name


async def _tx(client, auth, acc, description, category_id=None, amount="-10.00", kind="expense"):
    resp = await client.post(
        f"{API}/transactions",
        json={"account_id": acc, "date": "2026-11-01", "description": description, "amount": amount,
              "kind": kind, "category_id": category_id},
        headers=auth,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _suggest(client, auth, description, kind="expense"):
    return (
        await client.get(f"{API}/categorization/suggest", params={"description": description, "kind": kind},
                         headers=auth)
    ).json()


async def test_learns_from_manual_choice(client, auth):
    acc, cat = await _setup(client, auth)
    before = await _suggest(client, auth, "PIX ENVIADO · MARIA DIARISTA")
    assert before["category_id"] is None

    await _tx(client, auth, acc, "PIX ENVIADO · MARIA DIARISTA", cat["Contas da casa"])
    after = await _suggest(client, auth, "PIX ENVIADO · MARIA DIARISTA")
    assert after["category_id"] == cat["Contas da casa"]
    assert after["source"] == "rule_exact"


async def test_correction_overrides_rule_and_keyword(client, auth):
    acc, cat = await _setup(client, auth)
    # Sem histórico, "Wellhub" cai na palavra-chave de Assinaturas.
    assert (await _suggest(client, auth, "Wellhub Fulano"))["source"] == "keyword"

    tx = await _tx(client, auth, acc, "Wellhub Fulano", cat["Assinaturas"])
    resp = await client.patch(f"{API}/transactions/{tx['id']}", json={"category_id": cat["Saúde"]}, headers=auth)
    assert resp.status_code == 200

    s = await _suggest(client, auth, "Wellhub Fulano")
    assert (s["category_id"], s["source"]) == (cat["Saúde"], "rule_exact")

    stats = (await client.get(f"{API}/categorization/stats", headers=auth)).json()
    assert stats["corrected"] == 1  # a sugestão "Assinaturas" foi corrigida
    assert stats["rules"] >= 1


async def test_generalizes_variations_into_contains_rule(client, auth):
    acc, cat = await _setup(client, auth)
    await _tx(client, auth, acc, "Uber Uber *Trip Help.U", cat["Lazer"])
    await _tx(client, auth, acc, "Uber Eats Pedido", cat["Lazer"])

    rules = (await client.get(f"{API}/categorization/rules", headers=auth)).json()
    contains = [r for r in rules if r["match_type"] == "contains"]
    assert [r["pattern"] for r in contains] == ["uber"]

    s = await _suggest(client, auth, "Uber Flash entrega")
    assert (s["category_id"], s["source"]) == (cat["Lazer"], "rule_contains")


async def test_import_uses_learned_rules_and_records_feedback(client, auth):
    acc, cat = await _setup(client, auth)
    await _tx(client, auth, acc, "Google Youtubepremium", cat["Lazer"])

    headers = {**auth, "Content-Type": "application/octet-stream"}
    preview = (
        await client.post(f"{API}/imports/preview", params={"account_id": acc},
                          content=NUBANK_CARD_CSV.encode(), headers=headers)
    ).json()
    # NUBANK_CARD_CSV não tem YouTube; usa o próprio Uber para checar o aprendizado no import.
    uber = preview["items"][0]
    assert uber["suggestion_source"] == "keyword"
    uber["category_id"] = cat["Lazer"]  # usuário corrige no preview

    payload = {
        k: preview[k]
        for k in ("account_id", "institution", "statement_kind", "file_format", "file_sha256",
                  "period_start", "period_end")
    }
    payload["items"] = [{k: v for k, v in i.items() if k != "status"} for i in preview["items"]]
    assert (await client.post(f"{API}/imports/commit", json=payload, headers=auth)).status_code == 201

    s = await _suggest(client, auth, "Uber Uber *Trip Help.U")
    assert (s["category_id"], s["source"]) == (cat["Lazer"], "rule_exact")
    stats = (await client.get(f"{API}/categorization/stats", headers=auth)).json()
    assert stats["corrected"] >= 1


async def test_apply_to_uncategorized_and_delete_rule(client, auth):
    acc, cat = await _setup(client, auth)
    await _tx(client, auth, acc, "PADARIA PAO QUENTE")  # sem categoria
    await _tx(client, auth, acc, "PADARIA PAO QUENTE", cat["Mercado"])  # ensina

    applied = (await client.post(f"{API}/categorization/apply", headers=auth)).json()
    assert applied == {"updated": 1}
    pending = (await client.get(f"{API}/transactions", params={"uncategorized": "true"}, headers=auth)).json()
    assert pending["total"] == 0

    rules = (await client.get(f"{API}/categorization/rules", headers=auth)).json()
    rule_id = next(r["id"] for r in rules if r["pattern"] == "padaria pao quente")
    assert (await client.delete(f"{API}/categorization/rules/{rule_id}", headers=auth)).status_code == 204
    s = await _suggest(client, auth, "PADARIA PAO QUENTE")
    assert s["source"] != "rule_exact"


async def test_import_flags_split_manual_entry_by_its_total(client, auth):
    """Lançamento manual dividido em categorias: o extrato o reconhece pelo total, não pelas partes."""
    acc, cat = await _setup(client, auth)
    manual = await _tx(client, auth, acc, "Uber", amount="-12.55")
    r = await client.put(f"{API}/transactions/{manual['id']}/split", headers=auth, json={"parts": [
        {"category_id": cat["Transporte"], "amount": "10.00"}, {"category_id": cat["Lazer"], "amount": "2.55"}]})
    assert r.status_code == 200, r.text
    headers = {**auth, "Content-Type": "application/octet-stream"}
    preview = (await client.post(f"{API}/imports/preview", params={"account_id": acc},
                                 content=NUBANK_CARD_CSV.encode(), headers=headers)).json()
    statuses = sorted(i["status"] for i in preview["items"] if i["amount"] == "-12.55")
    assert statuses == ["new", "possible_duplicate"]
