"""Leitores de extrato com dados sintéticos (nunca extratos reais no repositório)."""

import datetime as dt
import uuid
from decimal import Decimal

import pytest

from app.modules.imports.parsing import StatementError, parse_statement
from app.modules.imports.parsing import itau, nubank
from app.modules.imports.parsing.enrich import enrich
from app.modules.imports.parsing.text import parse_br_amount, parse_flex_amount
from app.modules.imports.service import dedup_hashes

D = Decimal


def _kinds(statement):
    return [(t.kind, t.amount) for t in statement.transactions]


def test_amount_parsing():
    assert parse_br_amount("1.234,56") == D("1234.56")
    assert parse_br_amount("−R$ 475,47") == D("-475.47")
    assert parse_flex_amount("- 475,47") == D("-475.47")
    assert parse_flex_amount("-12.55") == D("-12.55")
    assert parse_flex_amount("1.234.567") == D("1234567")


NUBANK_CHECKING_CSV = """Data,Valor,Identificador,Descrição
01/10/2026,-1500.00,aaaa-1,Transferência enviada pelo Pix - Ana Souza - •••.111.222-•• - BANCO X (0001) Agência: 1 Conta: 2-3
02/10/2026,-45.00,aaaa-2,Transferência enviada pelo Pix - JOAO DA SILVA - •••.333.444-•• - PICPAY (0380)
07/10/2026,810.50,aaaa-3,Transferência Recebida - EMPRESA XPTO - 00.000.000/0001-00 - CAIXA
09/10/2026,-475.47,aaaa-4,Pagamento de fatura
17/10/2026,-7000.00,aaaa-5,Aplicação RDB
"""


def test_nubank_checking_csv():
    st = enrich(parse_statement(NUBANK_CHECKING_CSV.encode()), "Ana Souza")
    assert (st.institution, st.statement_kind, st.file_format) == ("nubank", "checking", "csv")
    assert [t.description for t in st.transactions[:3]] == [
        "Pix enviado · Ana Souza",
        "Pix enviado · JOAO DA SILVA",
        "Transferência recebida · EMPRESA XPTO",
    ]
    assert _kinds(st) == [
        ("transfer", D("-1500.00")),  # Pix para si mesmo
        ("expense", D("-45.00")),
        ("income", D("810.50")),
        ("card_payment", D("-475.47")),
        ("investment", D("-7000.00")),  # aplicação
    ]
    assert st.transactions[0].external_id == "aaaa-1"


NUBANK_CARD_CSV = """date,title,amount
2026-10-31,Uber Uber *Trip Help.U,"12,55"
2026-10-31,Dl *Uberrides,"12,55"
2026-10-09,Pagamento recebido,"- 475,47"
2026-10-02,Loja X - Parcela 8/12,364.51
2026-10-03,Estorno de compra,"-20,00"
"""


def test_nubank_card_csv():
    st = parse_statement(NUBANK_CARD_CSV.encode("utf-8-sig"))
    assert (st.institution, st.statement_kind) == ("nubank", "credit_card")
    assert _kinds(st) == [
        ("expense", D("-12.55")),
        ("expense", D("-12.55")),
        ("card_payment", D("475.47")),
        ("expense", D("-364.51")),
        ("refund", D("20.00")),
    ]
    parcel = st.transactions[3]
    assert (parcel.installment_no, parcel.installment_total) == (8, 12)


def test_nubank_card_pdf_text():
    pages = [
        "Olá.\nFATURA 09 NOV 2026 EMISSÃO E ENVIO 02 NOV 2026\n",
        "FATURA 09 NOV 2026 EMISSÃO E ENVIO 02 NOV 2026\n"
        "TRANSAÇÕES DE 02 OUT A 02 NOV\n"
        "Fulano R$ 406,51\n"
        "02 OUT Loja X - Parcela 8/12 R$ 364,51\n"
        "31 OUT •••• 3235 Uber Uber *Trip Help.U R$ 12,55\n"
        "Pagamentos -R$ 475,47\n"
        "09 OUT Pagamento em 09 OUT −R$ 475,47\n",
    ]
    st = nubank.parse_card_pdf(pages)
    assert st.period_start == dt.date(2026, 10, 2) and st.period_end == dt.date(2026, 11, 2)
    assert [t.description for t in st.transactions] == [
        "Loja X - Parcela 8/12",
        "Uber Uber *Trip Help.U",  # prefixo do cartão removido = igual ao CSV
        "Pagamento da fatura",
    ]
    assert _kinds(st)[2] == ("card_payment", D("475.47"))


def test_nubank_card_pdf_infers_previous_year():
    pages = [
        "EMISSÃO E ENVIO 05 JAN 2027\nTRANSAÇÕES DE 05 DEZ A 05 JAN\n"
        "28 DEZ Presente R$ 50,00\n02 JAN Café R$ 9,90\n"
    ]
    st = nubank.parse_card_pdf(pages)
    assert [t.date for t in st.transactions] == [dt.date(2026, 12, 28), dt.date(2027, 1, 2)]


def test_nubank_checking_pdf_text_matches_csv_descriptions():
    pages = [
        "Ana Souza\n01 DE OUTUBRO DE 2026 a 31 DE OUTUBRO DE 2026 VALORES EM R$\n"
        "Saldo inicial 9.132,01\nTotal de entradas +810,50\nMovimentações\n"
        "01 OUT 2026 Total de saídas - 1.500,00\n"
        "Transferência enviada pelo Pix Ana Souza - •••.111.222-•• - BANCO 1.500,00\n"
        "X (0001) Agência: 1 Conta: 2-3\n"
        "07 OUT 2026 Total de entradas + 810,50\n"
        "Transferência Recebida EMPRESA XPTO - 00.000.000/0001- 810,50\n"
        "Tem alguma dúvida? ligue\n",
        "Ana Souza\n01 DE OUTUBRO DE 2026 a 31 DE OUTUBRO DE 2026 VALORES EM R$\n"
        "09 OUT 2026 Total de saídas - 475,47\nPagamento de fatura 475,47\n",
    ]
    st = enrich(nubank.parse_checking_pdf(pages), "Ana Souza")
    assert [(t.date.day, t.kind, t.amount, t.description) for t in st.transactions] == [
        (1, "transfer", D("-1500.00"), "Pix enviado · Ana Souza"),
        (7, "income", D("810.50"), "Transferência recebida · EMPRESA XPTO"),
        (9, "card_payment", D("-475.47"), "Pagamento de fatura"),
    ]


def test_itau_checking_pdf_text():
    pages = [
        "Saldo em conta\nR$ 1.000,00\nExtrato conta corrente\n"
        "Data Lançamentos Descrição Valor (R$) Saldo (R$)\n"
        "19/11/2026 1.000,00\n"
        "19/11/2026 PIX ENVIADO RICARDO DE -17,00\n"
        "ARAUJO\n"
        "13/11/2026 PAGAMENTO DE PIX QR DYAUTO MANUTENCAO -515,00\n"
        "CODE AUTOMOTIVA LTDA\n"
        "13/11/2026 SALÁRIO EMPRESA S.A. 5.917,60\n"
        "01/11/2026 PAGAMENTO DE FATURA FATURA PAGA ITAU -11.481,35\n"
        "UNICLAS\n"
        "Posição consolidada\nsaldo 1,00\n"
    ]
    st = enrich(itau.parse_checking_pdf(pages), "Ana Souza")
    assert [(t.kind, t.amount, t.description) for t in st.transactions] == [
        ("expense", D("-17.00"), "PIX ENVIADO · RICARDO DE ARAUJO"),
        ("expense", D("-515.00"), "PIX QR · DYAUTO MANUTENCAO AUTOMOTIVA LTDA"),
        ("income", D("5917.60"), "SALÁRIO EMPRESA S.A."),
        ("card_payment", D("-11481.35"), "PAGAMENTO DE FATURA FATURA PAGA ITAU UNICLAS"),
    ]
    assert st.transactions[2].category_hint == "salario"


def test_itau_card_blocks():
    first_page = "Resumo da fatura em R$\nVencimento: 08/11/2026\nEmissão: 01/11/2026\nItaú"
    blocks = [
        "Pagamentos efetuados\nDATA VALOR EM R$\n01/10 Pagamento via conta -10.358,12\n"
        "P Total dos pagamentos -10.358,12\n"
        "Lançamentos: compras e saques\nANA SOUZA\nDATA ESTABELECIMENTO VALOR EM R$\n"
        "30/07 LOJA PARCELADA 04/10 605,50\noutros TAUBATE\n"
        "30/09 DL *UberRidesS 14,35\ntransporte Sao Paulo\n",
        "Lançamentos: compras e saques\n"
        "02/10 PB *CRWell 01/03 413,34\nsaúde Porto Alegre\n"
        "03/10 ESTORNO LOJA -20,00\noutros SP\n"
        "27/10 99*SAO PAULOBR 12,50 .\ntransporte SAO PAULO\n"
        "Lançamentos internacionais\nDATAESTABELECIMENTO US$ R$\n"
        "21/10 SERVICO ONLINE 116,61\n110,00 BRL 21,96\n"
        "Repasse de IOF em R$ 4,08\n"
        "Compras parceladas - próximas faturas\n30/07 LOJA PARCELADA 05/10 605,50\n",
    ]
    st = itau.parse_card_pdf(first_page, blocks)
    rows = [(t.date, t.kind, t.amount, t.installment_no, t.category_hint) for t in st.transactions]
    assert rows == [
        (dt.date(2026, 10, 1), "card_payment", D("10358.12"), None, None),
        (dt.date(2026, 10, 1), "expense", D("-605.50"), 4, None),  # parcela 4 → início do período
        (dt.date(2026, 9, 30), "expense", D("-14.35"), None, "transporte"),
        (dt.date(2026, 10, 2), "expense", D("-413.34"), 1, "saude"),
        (dt.date(2026, 10, 3), "refund", D("20.00"), None, None),
        (dt.date(2026, 10, 27), "expense", D("-12.50"), None, "transporte"),
        (dt.date(2026, 10, 21), "expense", D("-116.61"), None, None),
        (dt.date(2026, 11, 1), "expense", D("-4.08"), None, None),
    ]
    assert st.transactions[1].notes == "Compra original em 30/07/2026"


OFX_CHECKING = """OFXHEADER:100
DATA:OFXSGML
<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><BANKACCTFROM><BANKID>0341</BANKID></BANKACCTFROM>
<BANKTRANLIST><DTSTART>20261001<DTEND>20261031
<STMTTRN><TRNTYPE>DEBIT<DTPOSTED>20261002120000[-3:BRT]<TRNAMT>-45.00<FITID>F1<MEMO>PIX ENVIADO JOAO
<STMTTRN><TRNTYPE>CREDIT<DTPOSTED>20261005<TRNAMT>5000.00<FITID>F2<MEMO>SALARIO EMPRESA</STMTTRN>
</BANKTRANLIST></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>
"""

OFX_CARD = """<OFX><CREDITCARDMSGSRSV1><CCSTMTTRNRS><CCSTMTRS><BANKTRANLIST>
<STMTTRN><DTPOSTED>20261010<TRNAMT>-99.90<FITID>C1<MEMO>Loja - Parcela 2/3</STMTTRN>
<STMTTRN><DTPOSTED>20261011<TRNAMT>500.00<FITID>C2<MEMO>Pagamento recebido</STMTTRN>
</BANKTRANLIST></CCSTMTRS></CCSTMTTRNRS></CREDITCARDMSGSRSV1></OFX>"""


def test_ofx_checking_and_card():
    st = enrich(parse_statement(OFX_CHECKING.encode("cp1252")), None)
    assert (st.institution, st.statement_kind, st.file_format) == ("itau", "checking", "ofx")
    assert st.period_start == dt.date(2026, 10, 1)
    assert _kinds(st) == [("expense", D("-45.00")), ("income", D("5000.00"))]
    assert st.transactions[0].external_id == "F1"
    assert st.transactions[1].category_hint == "salario"

    card = parse_statement(OFX_CARD.encode())
    assert card.statement_kind == "credit_card"
    assert _kinds(card) == [("expense", D("-99.90")), ("card_payment", D("500.00"))]
    assert card.transactions[0].installment_no == 2


def test_unsupported_files():
    with pytest.raises(StatementError):
        parse_statement(b"coluna1;coluna2\n1;2\n")
    with pytest.raises(StatementError):
        parse_statement(b"")
    with pytest.raises(StatementError):
        parse_statement(b"%PDF-1.4 isto nao e um pdf de verdade")


def test_dedup_hash_uses_occurrence_not_description():
    account = uuid.uuid4()
    a = nubank.parse_card_csv(NUBANK_CARD_CSV).transactions
    hashes = dedup_hashes(account, a)
    # Duas compras iguais no mesmo dia geram hashes diferentes…
    assert hashes[0] != hashes[1]
    # …e o mesmo arquivo gera sempre os mesmos hashes.
    assert hashes == dedup_hashes(account, nubank.parse_card_csv(NUBANK_CARD_CSV).transactions)
    # Descrição diferente (outro formato do mesmo extrato) não muda o hash.
    a[0].description = "outra coisa"
    assert dedup_hashes(account, a) == hashes
    # Outra conta, outros hashes.
    assert dedup_hashes(uuid.uuid4(), a) != hashes


def test_itau_compact_layout_with_spaced_titles_and_split_numbers():
    """Faturas novas do Itaú: fonte pequena, títulos com letras espaçadas e números quebrados."""
    from app.modules.imports.parsing.itau import parse_card_pdf, repair_numbers

    assert repair_numbers("30/07 MARMORARIATAUB 03/10 605,5 0") == "30/07 MARMORARIATAUB 03/10 605,50"
    assert repair_numbers("07/08 TAUBRASIL MOVE 02/10 1.565 ,70") == "07/08 TAUBRASIL MOVE 02/10 1.565,70"
    assert repair_numbers("05/09 SHOPEE *ELECTR 01/1 0 312,73") == "05/09 SHOPEE *ELECTR 01/10 312,73"
    assert repair_numbers("25/10 BMB *VivoEa 12/12 30,00") == "25/10 BMB *VivoEa 12/12 30,00"

    first_page = "Resumo da fatura em R$\nVencimento: 08/10/2026\nEmissão: 01/10/2026\nItaú"
    blocks = [
        "\n".join([
            "Pa ga me nt os e fet u ad o s",
            "DATA VALOR EM R$",
            "01/09 Pagamento via conta -8.690,39",
            "La nça me nt os : co m pr as e sa qu es",
            "DATA ESTABELECIMENTO VALOR EM R$",
            "25/10 BMB *VivoEa 12/12 30,00",
            "30/07 MARMORARIATAUB 03/10 605,5 0",
            "outros TAUBATE",
            "07/08 TAUBRASIL MOVE 02/10 1.565 ,70",
            "casa TAUBATE",
            "03/09 MERCADOLIVRE*FASTBUYCAM -37,08",
            "outros CAMPINAS",
            "06/09 99*SAO PAULOBR 17,60",
            "transporte SAO PAULO",
        ]),
    ]
    st = parse_card_pdf(first_page, blocks)
    by_desc = {t.description: t for t in st.transactions}
    assert by_desc["Pagamento da fatura"].kind == "card_payment"
    vivo = by_desc["BMB *VivoEa"]
    # 25/10 numa fatura fechada em 01/10/2026 é de 2025 (12ª parcela): entra no período desta fatura.
    assert (vivo.installment_no, vivo.installment_total) == (12, 12) and vivo.date == dt.date(2026, 9, 1)
    assert by_desc["MARMORARIATAUB"].amount == D("-605.50") and by_desc["MARMORARIATAUB"].installment_no == 3
    assert by_desc["TAUBRASIL MOVE"].amount == D("-1565.70")
    assert by_desc["MERCADOLIVRE*FASTBUYCAM"].kind == "refund"
    assert by_desc["99*SAO PAULOBR"].category_hint == "transporte"
    assert sum(-t.amount for t in st.transactions if t.kind != "card_payment") == D("2181.72")


def test_inferred_year_never_after_reference():
    from app.modules.imports.parsing.text import date_with_inferred_year

    ref = dt.date(2026, 10, 1)
    assert date_with_inferred_year(25, 10, ref) == dt.date(2025, 10, 25)
    assert date_with_inferred_year(1, 10, ref) == dt.date(2026, 10, 1)
    assert date_with_inferred_year(15, 12, ref) == dt.date(2025, 12, 15)
    assert date_with_inferred_year(20, 9, ref) == dt.date(2026, 9, 20)


INTER_CSV = """ Extrato Conta Corrente 
Conta ;123456789
Período ;01/10/2026 a 31/10/2026
Saldo ;150,00

Data Lançamento;Histórico;Descrição;Valor;Saldo
20/10/2026;Pix enviado ;Fulano de Tal;-25,00;150,00
10/10/2026;Pix recebido ;Ciclano Souza;175,00;175,00
"""


def test_inter_csv_and_ofx():
    st = parse_statement(INTER_CSV.encode("utf-8"))
    assert (st.institution, st.statement_kind, st.file_format) == ("inter", "checking", "csv")
    assert st.period_start == dt.date(2026, 10, 1) and st.period_end == dt.date(2026, 10, 31)
    sent, received = st.transactions
    assert sent.description == "Pix enviado · Fulano de Tal" and sent.amount == D("-25.00") and sent.kind == "expense"
    assert received.kind == "income"

    ofx_text = """OFXHEADER:100
<OFX><SIGNONMSGSRSV1><SONRS><FI><ORG>Banco Intermedium S/A</ORG><FID>077</FID></FI></SONRS></SIGNONMSGSRSV1>
<BANKMSGSRSV1><STMTTRNRS><STMTRS><BANKACCTFROM><BANKID>077</BANKID></BANKACCTFROM><BANKTRANLIST>
<DTSTART>20261001</DTSTART><DTEND>20261031</DTEND>
<STMTTRN><TRNTYPE>PAYMENT</TRNTYPE><DTPOSTED>20261020</DTPOSTED><TRNAMT>-25.00</TRNAMT><FITID>1</FITID>
<MEMO>Pix enviado: "00019 328788953 FULANO"</MEMO><NAME>Fulano de Tal</NAME></STMTTRN>
</BANKTRANLIST></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>"""
    st = parse_statement(ofx_text.encode())
    assert st.institution == "inter" and st.transactions[0].description == "Pix enviado · Fulano de Tal"


def test_inter_pdfs_from_text():
    from app.modules.imports.parsing import inter

    checking = inter.parse_checking_pdf([
        "Instituição: Banco Inter, Agência: 0001-9\nPeríodo: 27/08/2026 a 24/11/2026\n"
        "10 de Setembro de 2026 Saldo do dia: R$ 77,82 Valor Saldo por transação\n"
        'Pix enviado: "Cp :10573521-Fulano de Tal" -R$ 75,00 R$ 77,82\n'
        "3 de Novembro de 2026 Saldo do dia: R$ 1.152,82\n"
        'Pix recebido: "00019 328788953 CICLANO" R$ 1.075,00 R$ 1.152,82\n'
    ])
    assert [(t.date, t.amount, t.description) for t in checking.transactions] == [
        (dt.date(2026, 9, 10), D("-75.00"), "Pix enviado · Fulano de Tal"),
        (dt.date(2026, 11, 3), D("1075.00"), "Pix recebido · CICLANO"),
    ]
    assert inter.is_checking_pdf("instituicao banco inter saldo do dia")

    card = inter.parse_card_pdf([
        "Resumo da fatura\nData de Vencimento\nEste é o valor 12/08/2026\n",
        "Despesas da fatura\nCARTÃO 2306****8959\nData Movimentação Beneficiário Valor\n"
        "13 de out. 2025 CP PARC SHOPPING INTER (Parcela 10 de 10) - R$ 356,90\n"
        "20 de jul. 2026 IFOOD *RESTAURANTE - R$ 45,10\n"
        "22 de jul. 2026 ESTORNO IFOOD - + R$ 10,00\n"
        "13 de jul. 2026 PAGTO DEBITO AUTOMATICO - + R$ 356,90\n"
        "Total CARTÃO 2306****8959 R$ 392,00\nPróxima fatura\n10 de ago. 2026 NAO E LANCAMENTO - R$ 1,00",
    ])
    assert card.period_end == dt.date(2026, 8, 5)
    txs = {t.description: t for t in card.transactions}
    assert set(txs) == {"CP PARC SHOPPING INTER", "IFOOD *RESTAURANTE", "ESTORNO IFOOD", "Pagamento da fatura"}
    parc = txs["CP PARC SHOPPING INTER"]
    assert (parc.installment_no, parc.installment_total, parc.date) == (10, 10, dt.date(2026, 7, 6))
    assert txs["ESTORNO IFOOD"].kind == "refund" and txs["ESTORNO IFOOD"].amount == D("10.00")
    assert txs["Pagamento da fatura"].kind == "card_payment"
    assert sum(-t.amount for t in card.transactions if t.kind != "card_payment") == D("392.00")
