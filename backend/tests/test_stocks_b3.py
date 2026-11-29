import io

import openpyxl

API = "/api/v1"
HEADERS = ["Data do Negócio", "Tipo de Movimentação", "Mercado", "Prazo/Vencimento", "Instituição",
           "Código de Negociação", "Quantidade", "Preço", "Valor"]
MOV = (
    "Entrada/Saída;Data;Movimentação;Produto;Instituição;Quantidade;Preço unitário;Valor da Operação\n"
    "Credito;15/04/2026;Dividendo;PETR4 - PETROLEO BRASILEIRO S.A. PETROBRAS;XP;105;0,5;52,50\n"
    "Credito;15/04/2026;Juros Sobre Capital Próprio;PETR4 - PETROLEO;XP;105;0,2;21,00\n"
    "Credito;12/01/2026;Transferência - Liquidação;PETR4 - PETROLEO;XP;100;35,5;3550\n"
    "Credito;20/05/2026;Desdobro;PETR4 - PETROLEO;XP;55;-;-\n"
)


def _xlsx(rows: list[list]) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(HEADERS)
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


async def _send(client, auth, content: bytes, dry_run: bool):
    return await client.post(f"{API}/stocks/import-b3", params={"dry_run": str(dry_run).lower()}, content=content,
                             headers={**auth, "Content-Type": "application/octet-stream"})


async def test_import_trades_incomes_and_split(client, auth):
    trades = _xlsx([
        ["02/01/2026", "Compra", "Mercado à Vista", "-", "XP", "PETR4", 100, 35.5, 3550],
        ["03/01/2026", "Compra", "Mercado Fracionário", "-", "XP", "PETR4F", 5, "R$36,00", "R$180,00"],
        ["10/03/2026", "Venda", "Mercado à Vista", "-", "XP", "PETR4", 50, 40, 2000],
    ])
    preview = (await _send(client, auth, trades, True)).json()
    assert (preview["file_kind"], preview["new_trades"], preview["imported"], preview["error"]) == (
        "negociacao", 3, False, None)
    assert (await client.get(f"{API}/stocks", headers=auth)).json()["positions"] == []

    done = (await _send(client, auth, trades, False)).json()
    assert done["imported"] is True
    [pos] = (await client.get(f"{API}/stocks", headers=auth)).json()["positions"]
    assert (pos["ticker"], pos["quantity"].rstrip("0").rstrip(".")) == ("PETR4", "55")

    # De novo: tudo já existe.
    again = (await _send(client, auth, trades, True)).json()
    assert (again["new_trades"], again["duplicates"]) == (0, 3)

    mov = (await _send(client, auth, MOV.encode(), False)).json()
    assert (mov["file_kind"], mov["new_incomes"], mov["new_trades"]) == ("movimentacao", 2, 1)
    assert mov["ignored"] == {"Transferência - Liquidação": 1}
    data = (await client.get(f"{API}/stocks", headers=auth)).json()
    [pos] = data["positions"]
    # Desdobro: tinha 55, recebeu 55 → 110.
    assert pos["quantity"].rstrip("0").rstrip(".") == "110"
    assert len(data["incomes"]) == 2


async def test_sell_without_buy_is_reported(client, auth):
    sells = _xlsx([["10/03/2026", "Venda", "Mercado à Vista", "-", "XP", "VALE3", 10, 60, 600]])
    preview = (await _send(client, auth, sells, True)).json()
    assert preview["error"] and "VALE3" in preview["error"]
    assert (await _send(client, auth, sells, False)).status_code == 422


async def test_rejects_other_files(client, auth):
    resp = await _send(client, auth, b"a,b\n1,2\n", True)
    assert resp.status_code == 422
