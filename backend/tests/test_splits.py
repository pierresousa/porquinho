import uuid
from decimal import Decimal

from app.modules.splits.engine import settle, split_amount
from tests.test_groups import _group, _in, _invite, _user

API = "/api/v1"
D = Decimal


def test_split_amount_and_settle():
    a, b, c = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    assert split_amount(D("10.00"), [(a, 1), (b, 1), (c, 1)]) == {a: D("3.34"), b: D("3.33"), c: D("3.33")}
    assert split_amount(D("100.00"), [(a, 1), (b, 1), (c, 2)]) == {a: D("25.00"), b: D("25.00"), c: D("50.00")}
    assert settle({a: D("200"), b: D("-100"), c: D("-100")}) == [(b, a, D("100.00")), (c, a, D("100.00"))] or \
        settle({a: D("200"), b: D("-100"), c: D("-100")}) == [(c, a, D("100.00")), (b, a, D("100.00"))]


async def _join(client, headers, token, **body):
    return await client.post(f"{API}/split-invites/{token}/accept", json=body, headers=headers)


async def test_friends_and_family_split(client, auth):
    ana = auth
    created = await client.post(f"{API}/splits", json={"name": "Viagem Ouro Preto"}, headers=ana)
    assert created.status_code == 201, created.text
    split = created.json()
    sid = split["id"]
    assert split["is_owner"] and split["people"] == 1 and split["participants"][0]["name"] == "Ana Souza"

    invite = (await client.post(f"{API}/splits/{sid}/invites", headers=ana)).json()
    token = invite["token"]
    assert invite["url"].endswith(f"/divisao/convite/{token}")
    info = (await client.get(f"{API}/split-invites/{token}")).json()  # público
    assert info == {"split_name": "Viagem Ouro Preto", "invited_by": "Ana Souza", "people": 1, "status": "valid"}

    # Bia entra sozinha.
    bia = await _user(client, "bia@porquinho.com.br", "Bia Lima")
    joined = await _join(client, bia, token)
    assert joined.status_code == 200, joined.text
    assert (await _join(client, bia, token)).status_code == 409

    # Carla entra com a família (ela + Davi, do grupo "Casa da Carla").
    carla = await _user(client, "carla@porquinho.com.br", "Carla Dias")
    casa = await _group(client, carla, "Casa da Carla")
    family_invite = await _invite(client, _in(carla, casa))
    davi = await _user(client, "davi@porquinho.com.br", "Davi Dias")
    assert (await client.post(f"{API}/invites/{family_invite['token']}/accept", headers=davi)).status_code == 200
    options = (await client.get(f"{API}/splits/join-options", headers=carla)).json()
    assert [o["name"] for o in options] == ["Casa da Carla"] and len(options[0]["members"]) == 2
    joined = await _join(client, carla, token, workspace_id=casa)
    assert joined.status_code == 200, joined.text
    detail = joined.json()
    family = next(p for p in detail["participants"] if p["household"])
    assert family["weight"] == 2 and {m["name"] for m in family["members"]} == {"Carla Dias", "Davi Dias"}
    assert detail["people"] == 4 and detail["parties"] == 3

    # Davi já está coberto pela família: não entra de novo, mas vê e lança pela família.
    assert (await _join(client, davi, token)).status_code == 409
    davi_view = (await client.get(f"{API}/splits", headers=davi)).json()
    assert [s["name"] for s in davi_view] == ["Viagem Ouro Preto"]

    ids = {p["name"]: p["id"] for p in detail["participants"]}
    resp = await client.post(f"{API}/splits/{sid}/expenses", json={"description": "Pousada", "amount": "400.00"},
                             headers=ana)
    assert resp.status_code == 201, resp.text
    resp = await client.post(f"{API}/splits/{sid}/expenses",
                             json={"description": "Jantar", "amount": "100.00"}, headers=davi)
    detail = resp.json()
    dinner = next(e for e in detail["expenses"] if e["description"] == "Jantar")
    assert dinner["paid_by"] == family["id"]  # Davi lança pela família
    nets = {p["name"]: p["net"] for p in detail["participants"]}
    # Pousada 400 → 100/100/200; Jantar 100 → 25/25/50
    assert nets == {"Ana Souza": "275.00", "Bia Lima": "-125.00", family["name"]: "-150.00"}
    assert detail["per_person"] == "125.00" and detail["total_spent"] == "500.00"
    assert {(s["from_name"], s["to_name"], s["amount"]) for s in detail["settlements"]} == {
        ("Bia Lima", "Ana Souza", "125.00"), (family["name"], "Ana Souza", "150.00"),
    }

    # Despesa só entre algumas partes.
    detail = (await client.post(
        f"{API}/splits/{sid}/expenses",
        json={"description": "Uber", "amount": "30.00", "paid_by": ids["Bia Lima"],
              "among": [ids["Bia Lima"], ids["Ana Souza"]]},
        headers=bia,
    )).json()
    nets = {p["name"]: p["net"] for p in detail["participants"]}
    assert nets["Bia Lima"] == "-110.00" and nets["Ana Souza"] == "260.00"

    # Acerto: Bia paga a Ana.
    detail = (await client.post(
        f"{API}/splits/{sid}/payments",
        json={"from_participant": ids["Bia Lima"], "to_participant": ids["Ana Souza"], "amount": "110.00"},
        headers=bia,
    )).json()
    assert [(s["from_name"], s["amount"]) for s in detail["settlements"]] == [(family["name"], "150.00")]

    # Permissões: Bia não apaga despesa da Ana nem renomeia; convidados não entram no workspace da Ana.
    pousada = next(e for e in detail["expenses"] if e["description"] == "Pousada")
    assert (await client.delete(f"{API}/splits/{sid}/expenses/{pousada['id']}", headers=bia)).status_code == 403
    assert (await client.patch(f"{API}/splits/{sid}", json={"name": "X"}, headers=bia)).status_code == 403
    ana_ws = next(w["id"] for w in (await client.get(f"{API}/auth/me", headers=ana)).json()["workspaces"])
    assert (await client.get(f"{API}/transactions", headers=_in(bia, ana_ws))).status_code in (403, 404)
    outsider = await _user(client, "eva@porquinho.com.br", "Eva")
    assert (await client.get(f"{API}/splits/{sid}", headers=outsider)).status_code == 404

    # Encerrar bloqueia mudanças.
    closed = (await client.patch(f"{API}/splits/{sid}", json={"status": "closed"}, headers=ana)).json()
    assert closed["status"] == "closed"
    blocked = await client.post(f"{API}/splits/{sid}/expenses", json={"description": "x", "amount": "1"}, headers=bia)
    assert blocked.status_code == 422
    assert (await client.get(f"{API}/split-invites/{token}")).json()["status"] == "closed"


async def test_split_created_in_family_workspace(client, auth):
    fam = await _group(client, auth, "Família")
    invite = await _invite(client, _in(auth, fam))
    bruno = await _user(client, "bruno@porquinho.com.br", "Bruno Souza")
    await client.post(f"{API}/invites/{invite['token']}/accept", headers=bruno)
    members = (await client.get(f"{API}/splits/join-options", headers=auth)).json()[0]["members"]
    ids = [m["user_id"] for m in members]

    resp = await client.post(f"{API}/splits", json={"name": "Churrasco", "member_ids": ids}, headers=_in(auth, fam))
    assert resp.status_code == 201, resp.text
    split = resp.json()
    me = split["participants"][0]
    assert me["household"] and me["weight"] == 2 and me["name"] == "Família (Ana)" and me["is_me"]

    # Bruno vê (é da família) e lança pela família; a Ana continua a principal.
    view = (await client.get(f"{API}/splits/{split['id']}", headers=bruno)).json()
    assert view["my_participant_id"] == me["id"] and view["is_owner"] is False

    # A Ana tira o Bruno da conta: a família passa a contar como 1 pessoa.
    only_me = [m["user_id"] for m in members if m["name"] == "Ana Souza"]
    updated = (await client.patch(
        f"{API}/splits/{split['id']}/participants/{me['id']}", json={"member_ids": only_me}, headers=auth
    )).json()
    assert updated["participants"][0]["weight"] == 1
    assert (await client.patch(
        f"{API}/splits/{split['id']}/participants/{me['id']}", json={"member_ids": ids}, headers=bruno
    )).status_code == 403


async def test_everyone_includes_late_joiners_edit_and_companions(client, auth):
    sid = (await client.post(f"{API}/splits", json={"name": "Praia"}, headers=auth)).json()["id"]
    # Lançada quando só a Ana estava: "todos" deve incluir quem entrar depois.
    detail = (await client.post(f"{API}/splits/{sid}/expenses", json={"description": "Pousada", "amount": "700.00"},
                                headers=auth)).json()
    assert detail["expenses"][0]["split_all"] is True
    token = (await client.post(f"{API}/splits/{sid}/invites", headers=auth)).json()["token"]

    # Bruno vem com a esposa e o filho: aparece como um, conta como 3.
    bruno = await _user(client, "bruno2@porquinho.com.br", "Bruno")
    joined = await _join(client, bruno, token, companions=["Carol", "Theo"])
    assert joined.status_code == 200, joined.text
    detail = joined.json()
    part = next(p for p in detail["participants"] if p["name"] == "Bruno")
    assert part["weight"] == 3 and [m["name"] for m in part["members"]] == ["Bruno", "Carol", "Theo"]
    nets = {p["name"]: p["net"] for p in detail["participants"]}
    assert nets == {"Ana Souza": "525.00", "Bruno": "-525.00"}  # 700 / 4 pessoas

    # Editar a despesa: valor e divisão só com a Ana.
    me = detail["my_participant_id"]
    eid = detail["expenses"][0]["id"]
    resp = await client.put(f"{API}/splits/{sid}/expenses/{eid}",
                            json={"description": "Pousada (2 diárias)", "amount": "800.00", "among": [me]}, headers=auth)
    assert resp.status_code == 200, resp.text
    edited = resp.json()["expenses"][0]
    assert (edited["description"], edited["amount"], edited["split_all"]) == ("Pousada (2 diárias)", "800.00", False)
    assert (await client.put(f"{API}/splits/{sid}/expenses/{eid}",
                             json={"description": "x", "amount": "1.00"}, headers=bruno)).status_code == 403

    # Bruno ajusta quem ele representa (o filho não vai mais).
    updated = (await client.patch(f"{API}/splits/{sid}/participants/{part['id']}",
                                  json={"companions": ["Carol"]}, headers=bruno)).json()
    assert next(p for p in updated["participants"] if p["name"] == "Bruno")["weight"] == 2
