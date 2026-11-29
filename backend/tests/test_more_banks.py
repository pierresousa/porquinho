import datetime as dt
from decimal import Decimal as D

import pytest

from app.modules.imports.parsing import parse_statement
from app.modules.imports.parsing.banks import clean_description
from tests.test_imports_api import _account, _commit_payload, _preview

API = "/api/v1"


def _ofx(bank_id: str, memo: str, amount: str = "-50.00") -> bytes:
    return (
        "OFXHEADER:100\n<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><BANKACCTFROM>"
        f"<BANKID>{bank_id}<ACCTID>123</BANKACCTFROM><BANKTRANLIST><DTSTART>20261001<DTEND>20261031"
        f"<STMTTRN><TRNTYPE>DEBIT<DTPOSTED>20261005<TRNAMT>{amount}<FITID>1<MEMO>{memo}</STMTTRN>"
        "</BANKTRANLIST></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>"
    ).encode()


@pytest.mark.parametrize("bank_id,inst", [("0237", "bradesco"), ("001", "bb"), ("033", "santander"),
                                          ("336", "c6"), ("756", "sicoob"), ("104", "caixa")])
def test_ofx_identifies_bank(bank_id, inst):
    assert parse_statement(_ofx(bank_id, "COMPRA")).institution == inst


def test_ofx_cleans_description_and_detects_card_payment():
    st = parse_statement(_ofx("0237", "PIX ENVIADO 05/10 08:15 JOAO DA SILVA DOC 1234567"))
    assert st.transactions[0].description == "PIX ENVIADO JOAO DA SILVA"
    st = parse_statement(_ofx("033", "PAGTO CARTAO CREDITO", "-900.00"))
    assert st.transactions[0].kind == "card_payment"
    assert clean_description("TED 123456789") == "TED"


C6_CSV = (
    "Data de Compra;Nome no Cartão;Final do Cartão;Categoria;Descrição;Parcela;Valor (em US$);Cotação (em R$);Valor (em R$)\n"
    "05/10/2026;FULANO;1234;Supermercados;MERCADO BOM;Única;0;0;123,45\n"
    "20/08/2026;FULANO;1234;Eletrônicos;LOJA TECH;3/10;0;0;200,00\n"
    "12/10/2026;FULANO;1234;-;Inclusao de Pagamento;Única;0;0;-1500,00\n"
    "13/10/2026;FULANO;1234;-;Estorno LOJA X;Única;0;0;-30,00\n"
)


def test_c6_card_csv():
    st = parse_statement(C6_CSV.encode("utf-8-sig"))
    assert (st.institution, st.statement_kind) == ("c6", "credit_card")
    got = [(t.date, t.kind, t.amount, t.installment_no) for t in st.transactions]
    assert got == [
        (dt.date(2026, 10, 5), "expense", D("-123.45"), None),
        (dt.date(2026, 10, 20), "expense", D("-200.00"), 3),  # parcela 3 da compra de agosto
        (dt.date(2026, 10, 12), "card_payment", D("1500.00"), None),
        (dt.date(2026, 10, 13), "refund", D("30.00"), None),
    ]


async def test_import_c6_card_into_c6_account(client, auth):
    card = await _account(client, auth, "credit_card", "c6")
    preview = await _preview(client, auth, card, C6_CSV.encode("utf-8-sig"))
    assert preview.status_code == 200, preview.text
    assert preview.json()["institution"] == "c6"
    commit = await client.post(f"{API}/imports/commit", json=_commit_payload(preview.json()), headers=auth)
    assert commit.status_code == 201, commit.text
    # Conta de outro banco: aviso na prévia.
    other = await _account(client, auth, "credit_card", "santander")
    warned = (await _preview(client, auth, other, C6_CSV.encode("utf-8-sig"))).json()
    assert any("C6" in w for w in warned["warnings"])
