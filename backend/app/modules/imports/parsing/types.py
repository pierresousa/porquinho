import datetime as dt
from dataclasses import dataclass, field
from decimal import Decimal


class StatementError(Exception):
    """Arquivo não reconhecido ou ilegível. A mensagem vai para o usuário."""


class PasswordRequired(StatementError):
    """PDF protegido por senha (ou senha incorreta)."""

    def __init__(self, message: str, wrong_password: bool = False) -> None:
        super().__init__(message)
        self.wrong_password = wrong_password


@dataclass
class ParsedTransaction:
    date: dt.date
    amount: Decimal  # com sinal: negativo = saída
    description: str
    kind: str  # income | expense | refund | transfer | card_payment
    installment_no: int | None = None
    installment_total: int | None = None
    external_id: str | None = None
    category_hint: str | None = None  # slug de categoria padrão (seed.py)
    notes: str | None = None
    alt_ids: tuple[str, ...] = ()  # outros ids do mesmo lançamento na origem (Open Finance)


@dataclass
class ParsedStatement:
    institution: str  # nubank | itau | inter | other
    statement_kind: str  # checking | credit_card
    file_format: str  # csv | ofx | pdf
    transactions: list[ParsedTransaction]
    period_start: dt.date | None = None
    period_end: dt.date | None = None
    warnings: list[str] = field(default_factory=list)
    # Saldo informado pelo próprio extrato (fim do dia): (data, valor). Só conta corrente.
    balance: tuple[dt.date, Decimal] | None = None
