"""Detecta banco/formato do arquivo e chama o leitor certo."""

from app.modules.imports.parsing import banks, inter, itau, nubank, ofx
from app.modules.imports.parsing.pdf import column_blocks, page_texts, with_pdf
from app.modules.imports.parsing.text import normalize
from app.modules.imports.parsing.types import ParsedStatement, StatementError

SUPPORTED_HINT = (
    "Hoje aceitamos: Nubank (CSV e PDF da conta e da fatura), Itaú (PDF do extrato e da "
    "fatura), Inter (PDF e CSV da conta, PDF da fatura), C6 (CSV da fatura) e OFX de qualquer banco "
    "(Bradesco, Banco do Brasil, Santander, C6, Sicoob, Caixa…)."
)


def decode_text(data: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")


def _parse_pdf(data: bytes, password: str | None) -> ParsedStatement:
    def read(pdf) -> ParsedStatement:
        pages = page_texts(pdf)
        if not any(p.strip() for p in pages):
            raise StatementError(
                "Este PDF não tem texto (parece uma imagem escaneada). Baixe o extrato "
                "direto do app ou internet banking."
            )
        full = normalize("\n".join(pages))
        if nubank.is_card_pdf(full):
            return nubank.parse_card_pdf(pages)
        if nubank.is_checking_pdf(full):
            return nubank.parse_checking_pdf(pages)
        if itau.is_card_pdf(full):
            return itau.parse_card_pdf(pages[0], column_blocks(pdf))
        if itau.is_compact_card_pdf(full):
            tol = itau.COMPACT_X_TOLERANCE
            return itau.parse_card_pdf(page_texts(pdf, tol)[0], column_blocks(pdf, tol))
        if itau.is_checking_pdf(full):
            return itau.parse_checking_pdf(pages)
        if inter.is_card_pdf(full):
            return inter.parse_card_pdf(pages)
        if inter.is_checking_pdf(full):
            return inter.parse_checking_pdf(pages)
        from app.modules.financing.parsers import is_financing_statement  # noqa: PLC0415 — evita ciclo

        if is_financing_statement("\n".join(pages)):
            raise StatementError(
                "Este é o extrato de um financiamento. Importe-o em Planejar → Financiamentos."
            )
        raise StatementError(f"Não reconheci este PDF. {SUPPORTED_HINT}")

    return with_pdf(data, password, read)


def parse_statement(data: bytes, password: str | None = None) -> ParsedStatement:
    if not data:
        raise StatementError("O arquivo está vazio.")
    if data[:1024].lstrip().startswith(b"%PDF") or b"%PDF-" in data[:1024]:
        return _parse_pdf(data, password)

    text = decode_text(data)
    if ofx.is_ofx(text):
        return ofx.parse_ofx(text)

    first_line = text.lstrip("﻿").lstrip().splitlines()[0] if text.strip() else ""
    if banks.is_c6_card_csv(first_line):
        return banks.parse_c6_card_csv(text.lstrip("\ufeff").lstrip())
    if nubank.is_card_csv(first_line):
        return nubank.parse_card_csv(text.lstrip("﻿"))
    if nubank.is_checking_csv(first_line):
        return nubank.parse_checking_csv(text.lstrip("﻿"))
    if inter.is_checking_csv(text.lstrip("﻿")):
        return inter.parse_checking_csv(text.lstrip("﻿"))
    raise StatementError(f"Não reconheci este arquivo. {SUPPORTED_HINT}")
