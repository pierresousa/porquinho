"""Extração de texto de PDF, 100% em memória (pdfplumber sobre BytesIO)."""

import io
import logging
from collections.abc import Callable
from typing import TypeVar

from app.modules.imports.parsing.types import PasswordRequired, StatementError

# pdfminer é verboso com fontes malformadas (comum em PDFs de banco).
logging.getLogger("pdfminer").setLevel(logging.ERROR)
logger = logging.getLogger(__name__)

T = TypeVar("T")


def _is_password_error(exc: BaseException) -> bool:
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        name = type(current).__name__.lower()
        if "password" in name or "encrypt" in name or "password" in str(current).lower():
            return True
        current = current.__cause__ or current.__context__ or (
            current.args[0] if current.args and isinstance(current.args[0], BaseException) else None
        )
    return False


def with_pdf(data: bytes, password: str | None, fn: Callable[[object], T]) -> T:
    """Abre o PDF a partir dos bytes e entrega o objeto ``pdfplumber.PDF`` para ``fn``."""
    import pdfplumber  # import tardio: só carrega quando há PDF

    try:
        pdf = pdfplumber.open(io.BytesIO(data), password=password or "")
    except Exception as exc:
        if _is_password_error(exc):
            if password:
                raise PasswordRequired("Senha do PDF incorreta.", wrong_password=True) from None
            raise PasswordRequired("Este PDF é protegido por senha.") from None
        raise StatementError("Não consegui abrir este PDF.") from None
    try:
        return fn(pdf)
    except StatementError:
        raise
    except Exception as exc:
        if _is_password_error(exc):
            raise PasswordRequired("Este PDF é protegido por senha.") from None
        # Loga só o tipo e o ponto do erro (nunca o conteúdo do extrato).
        logger.error("Falha ao ler PDF: %s", type(exc).__name__, exc_info=exc)
        raise StatementError("Não consegui ler o conteúdo deste PDF.") from None
    finally:
        pdf.close()


def page_texts(pdf, x_tolerance: float = 3) -> list[str]:
    return [page.extract_text(x_tolerance=x_tolerance) or "" for page in pdf.pages]


def column_blocks(pdf, x_tolerance: float = 3) -> list[str]:
    """Para layouts em duas colunas (fatura Itaú): texto de cada coluna, em ordem.

    A divisa é a posição do cabeçalho "DATA" da coluna da direita; sem cabeçalho na
    página, usa uma posição padrão.
    """
    blocks: list[str] = []
    for page in pdf.pages:
        width = page.width
        right_headers = [
            w["x0"]
            for w in page.extract_words(x_tolerance=x_tolerance)
            if w["text"].startswith("DATA") and w["x0"] > width * 0.45
        ]
        split = (min(right_headers) - 2) if right_headers else width * 0.59
        for box in ((0, 0, split, page.height), (split, 0, width, page.height)):
            blocks.append(page.crop(box).extract_text(x_tolerance=x_tolerance) or "")
    return blocks
