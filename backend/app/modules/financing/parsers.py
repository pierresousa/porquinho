"""Escolhe o leitor do extrato de financiamento pelo conteúdo do PDF."""

from app.modules.financing import caixa, sicoob
from app.modules.financing.sicoob import ParsedFinancing
from app.modules.imports.parsing.types import StatementError

SUPPORTED = "Hoje leio o “Evolução do saldo devedor” do Sicoob e o “Demonstrativo de Evolução - Habitação” da Caixa."


def is_financing_statement(text: str) -> bool:
    return sicoob.is_sicoob_financing(text) or caixa.is_caixa_financing(text)


def parse(pages: list[str]) -> ParsedFinancing:
    text = "\n".join(pages)
    if sicoob.is_sicoob_financing(text):
        return sicoob.parse(pages)
    if caixa.is_caixa_financing(text):
        return caixa.parse(pages)
    raise StatementError(
        f"Não reconheci este PDF como extrato de financiamento. {SUPPORTED} Outros bancos você cadastra à mão."
    )
