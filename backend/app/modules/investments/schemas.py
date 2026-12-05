import datetime as dt
import uuid
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.modules.transactions.schemas import Ref


class ReserveSettingsIn(BaseModel):
    target_months: Annotated[int, Field(ge=1, le=36)] = 6
    target_amount_override: Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)] | None = None


class MovementIn(BaseModel):
    kind: Literal["opening", "deposit", "withdraw"]
    amount: Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)]
    date: dt.date | None = None  # padrão: hoje
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    goal_id: uuid.UUID | None = None  # aporte/resgate de um objetivo guardado na reserva


class LinkedTransaction(BaseModel):
    id: uuid.UUID
    date: dt.date
    description: str
    amount: Decimal
    account: str


class MovementOut(BaseModel):
    id: uuid.UUID
    date: dt.date
    amount: Decimal
    kind: Literal["opening", "deposit", "withdraw", "yield"]
    note: str | None
    created_by: str | None
    transaction: LinkedTransaction | None = None
    holder_id: uuid.UUID | None = None
    holder_name: str | None = None
    mine: bool = False  # a pessoa logada pode alterar
    snapshot_balance: Decimal | None = None  # saldo informado (em "Saldo inicial"/"Rendimento")
    included_in: dt.date | None = None  # aporte/resgate já contido no saldo informado nessa data
    goal_id: uuid.UUID | None = None
    goal_name: str | None = None


class SetBalanceIn(BaseModel):
    """Informa quanto a reserva vale hoje; a diferença vira 'rendimento/ajuste'."""

    balance: Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)]
    date: dt.date | None = None


class LinkIn(BaseModel):
    transaction_id: uuid.UUID
    as_transfer: bool = True  # tira o lançamento das despesas/ganhos (vira transferência)
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    goal_id: uuid.UUID | None = None


class Candidate(BaseModel):
    id: uuid.UUID
    date: dt.date
    description: str
    amount: Decimal
    kind: str
    account: str
    suggested: bool  # parece aplicação/resgate ou já foi vinculado algo parecido
    direction: Literal["deposit", "withdraw"]


class BalancePoint(BaseModel):
    month: str  # YYYY-MM
    balance: Decimal


class HolderOut(BaseModel):
    user_id: uuid.UUID | None
    name: str
    is_me: bool
    balance: Decimal
    share: Decimal | None  # fatia da reserva (0..1)
    saved: Decimal
    yield_total: Decimal
    last_update: dt.date | None  # último saldo informado ou movimentação


class ReserveGoalOut(BaseModel):
    id: uuid.UUID
    name: str
    icon: str | None
    amount: Decimal  # quanto da reserva está separado para o objetivo


class ReserveOut(BaseModel):
    target_months: int
    target_amount_override: Decimal | None
    monthly_expense: Decimal  # média dos últimos meses completos (com parcelas)
    expense_months_used: int
    target_amount: Decimal | None  # None = ainda sem base para calcular
    balance: Decimal
    progress: Decimal | None  # 0..1+
    months_covered: Decimal | None  # saldo ÷ gasto mensal
    remaining: Decimal | None
    status: Literal["no_target", "building", "reached"]
    movements: list[MovementOut]
    history: list[BalancePoint]
    holders: list[HolderOut] = []
    total_deposited: Decimal  # saldo inicial + aportes − resgates
    total_yield: Decimal  # rendimentos/ajustes informados
    earmarked: Decimal = Decimal("0")  # separado para objetivos (fora da conta de emergência)
    free_balance: Decimal = Decimal("0")  # saldo − separado para objetivos
    goals: list[ReserveGoalOut] = []




# ------------------------------------------------------------------ aplicações e resgates


class FlowMonth(BaseModel):
    month: str  # aaaa-mm
    applied: Decimal  # aplicações (saiu da conta para investir)
    redeemed: Decimal  # resgates (voltou para a conta)
    rebalanced_out: Decimal
    rebalanced_in: Decimal
    net: Decimal  # aplicado − resgatado (+ rebalanceamento líquido)


class FlowsOut(BaseModel):
    months: list[FlowMonth]
    applied: Decimal
    redeemed: Decimal
    net: Decimal
    candidates: int  # lançamentos antigos que parecem aplicação/resgate


class FlowCandidate(BaseModel):
    id: uuid.UUID
    date: dt.date
    description: str
    amount: Decimal
    kind: str  # como está hoje: transfer | expense | income
    account: Ref
    action: str  # como vai ficar: application | redemption


class ConvertIn(BaseModel):
    ids: list[uuid.UUID] = Field(min_length=1, max_length=500)


class ConvertOut(BaseModel):
    converted: int
