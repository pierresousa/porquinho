"""Leitura de extratos bancários.

Este pacote é "puro": não acessa banco de dados nem configurações. Recebe bytes
e devolve um ``ParsedStatement``. Tudo acontece em memória — nenhum arquivo é
gravado em disco em nenhum momento.

Para adicionar um banco novo: crie um módulo com as funções de leitura e
registre a detecção em ``detect.py``.
"""

from app.modules.imports.parsing.detect import parse_statement
from app.modules.imports.parsing.types import (
    ParsedStatement,
    ParsedTransaction,
    PasswordRequired,
    StatementError,
)

__all__ = [
    "ParsedStatement",
    "ParsedTransaction",
    "PasswordRequired",
    "StatementError",
    "parse_statement",
]
