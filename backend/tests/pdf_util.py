"""Gera um PDF mínimo (uma página, texto puro) para testar leitores de PDF sem arquivos reais."""


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def text_pdf(lines: list[str]) -> bytes:
    content = ["BT", "/F1 7 Tf", "9 TL", "20 820 Td"]
    for line in lines:
        content.append(f"({_escape(line)}) Tj T*")
    content.append("ET")
    stream = "\n".join(content).encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 842 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


# Extrato sintético no layout do Sicoob (dados inventados).
SICOOB_LINES = [
    "BANCOOB S/A - BANCOOB S/A Sistema de Controle de Credito Imobiliario - 9.84",
    "A2111RO - EVOLUCAO DE SALDO DEVEDOR TEORICO (SDT) - PRINCIPAL -",
    "Mutuario: (000000000001) FULANO DE TAL Matricula: 1 CPF: 000.000.000-00",
    "CARACTERISTICAS DO FINANCIAMENTO",
    "Data Assinatura : 5/Jan/2026 Plano : GEN/TP TTaxa : Categoria :",
    "Venc. 1a. Prest.: 10/Fev/2026 Prazo : 120 MReaj/Per : 7/ 1 M.Dissidio : 6",
    "Valor Financ. : 100.000,00 Juros : 12.00000000% Ind.Reaj : TR Carencia : 30",
    "Valor Avaliacao : 150.000,00 CES : 1.000 Cod/PerSD : 0/ 1",
    "CET : 13.1000 % PA :",
    "VENCTO. PRE/PRZ TX.JUROS VALOR A + J AMORTIZACAO CORR.MONET. JUROS",
    "10/02/26 12.000 100,00",
    "100.100,00 1.001000",
    "10/02/26 001/120 12.000 1.535,72 533,72 100,00 1.001,00 633,72 20,00 30,00 25,00 0,00 0,00",
    "1.610,72 99.466,28 10/02/26 1.610,72",
    "10/03/26 12.000 99,47",
    "99.565,75 1.001000",
    "10/03/26 002/120 12.000 1.535,13 538,03 99,47 995,66 637,50 20,00 30,00 25,00 0,00 0,00",
    "1.610,13 98.928,25 12/03/26 1.610,13",
    "AMORTIZACAO EXTRAORDINARIA PARA REDUCAO DO PRAZO DO FINANC",
    "DATA DA AMORTIZACAO: 20.03.26 VALOR DA AMORTIZACAO : R$ 5.000,00",
    "NOVO SALDO NA AMORTIZACAO : R$ 93.928,25 QTDE. PRESTACOES: 008",
    "10/04/26 12.000 93,93",
    "94.022,18 1.001000",
    "10/04/26 003/112 12.000 1.457,08 503,92 93,93 940,22 597,85 20,00 30,00 25,00 0,00 0,00",
    "1.532,08 93.424,33 10/04/26 1.532,08",
]
