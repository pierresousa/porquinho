"""Reserva de emergência.

Meta = meses de cobertura × gasto mensal médio (últimos 6 meses completos,
incluindo parcelas), ou um valor fixo definido pelo usuário.
"""

import datetime as dt
import re
import uuid
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import WorkspaceContext
from app.modules.accounts.models import FinancialAccount
from app.modules.auth.models import User
from app.modules.categorization.normalizer import merchant_key
from app.modules.imports.parsing.text import normalize
from app.modules.investments.models import EmergencyReserve, ReserveMovement
from app.modules.investments.schemas import (
    BalancePoint,
    Candidate,
    LinkedTransaction,
    LinkIn,
    MovementIn,
    MovementOut,
    ReserveOut,
    ReserveSettingsIn,
    SetBalanceIn,
)
from app.modules.transactions.models import Transaction
from app.modules.salary.service import add_months, average_expense, first_of_month, month_key, q
from app.shared.errors import InvalidInput, NotFound

EXPENSE_WINDOW_MONTHS = 6
HISTORY_MONTHS = 12
RATIO = Decimal("0.0001")
ZERO = Decimal("0.00")


async def _settings(session: AsyncSession, workspace_id: uuid.UUID) -> EmergencyReserve:
    reserve = await session.get(EmergencyReserve, workspace_id)
    if reserve is None:
        reserve = EmergencyReserve(workspace_id=workspace_id, target_months=6)
        session.add(reserve)
        await session.flush()
    return reserve


async def _balance(session: AsyncSession, workspace_id: uuid.UUID, until: dt.date | None = None) -> Decimal:
    stmt = select(func.coalesce(func.sum(ReserveMovement.amount), 0)).where(
        ReserveMovement.workspace_id == workspace_id
    )
    if until is not None:
        stmt = stmt.where(ReserveMovement.date <= until)
    return q(await session.scalar(stmt))


async def summary(session: AsyncSession, workspace_id: uuid.UUID, today: dt.date | None = None) -> ReserveOut:
    today = today or dt.date.today()
    reserve = await _settings(session, workspace_id)
    monthly, used = await average_expense(
        session, workspace_id, today, months=EXPENSE_WINDOW_MONTHS, include_installments=True
    )
    balance = await _balance(session, workspace_id)

    if reserve.target_amount_override is not None:
        target = q(reserve.target_amount_override)
    elif monthly > 0:
        target = q(monthly * reserve.target_months)
    else:
        target = None

    progress = (balance / target).quantize(RATIO) if target else None
    covered = (balance / monthly).quantize(Decimal("0.1")) if monthly > 0 else None
    if target is None:
        status = "no_target"
    elif balance >= target:
        status = "reached"
    else:
        status = "building"

    rows = await session.execute(
        select(ReserveMovement, User.name, Transaction, FinancialAccount.name)
        .outerjoin(User, User.id == ReserveMovement.created_by)
        .outerjoin(Transaction, Transaction.id == ReserveMovement.transaction_id)
        .outerjoin(FinancialAccount, FinancialAccount.id == Transaction.account_id)
        .where(ReserveMovement.workspace_id == workspace_id)
        .order_by(ReserveMovement.date.desc(), ReserveMovement.created_at.desc())
        .limit(100)
    )
    movements = [
        MovementOut(
            id=m.id, date=m.date, amount=m.amount, kind=m.kind, note=m.note, created_by=name,
            transaction=(
                LinkedTransaction(id=tx.id, date=tx.date, description=tx.description, amount=tx.amount,
                                  account=account or "")
                if tx is not None
                else None
            ),
        )
        for m, name, tx, account in rows
    ]
    totals = dict(
        (
            await session.execute(
                select(ReserveMovement.kind, func.coalesce(func.sum(ReserveMovement.amount), 0))
                .where(ReserveMovement.workspace_id == workspace_id)
                .group_by(ReserveMovement.kind)
            )
        ).all()
    )

    history = []
    start = add_months(first_of_month(today), -(HISTORY_MONTHS - 1))
    for k in range(HISTORY_MONTHS):
        month = add_months(start, k)
        month_end = add_months(month, 1) - dt.timedelta(days=1)
        history.append(BalancePoint(month=month_key(month), balance=await _balance(session, workspace_id, month_end)))

    return ReserveOut(
        target_months=reserve.target_months,
        target_amount_override=reserve.target_amount_override,
        monthly_expense=monthly,
        expense_months_used=used,
        target_amount=target,
        balance=balance,
        progress=progress,
        months_covered=covered,
        remaining=max(target - balance, ZERO) if target is not None else None,
        status=status,
        movements=movements,
        history=history,
        total_deposited=q(sum((Decimal(v) for k, v in totals.items() if k != "yield"), ZERO)),
        total_yield=q(Decimal(totals.get("yield", 0))),
    )


async def update_settings(session: AsyncSession, workspace_id: uuid.UUID, data: ReserveSettingsIn) -> None:
    reserve = await _settings(session, workspace_id)
    reserve.target_months = data.target_months
    reserve.target_amount_override = data.target_amount_override
    await session.flush()


async def add_movement(session: AsyncSession, ctx: WorkspaceContext, data: MovementIn) -> ReserveMovement:
    day = data.date or dt.date.today()
    if day > dt.date.today() + dt.timedelta(days=1):
        raise InvalidInput("A data não pode estar no futuro.")
    amount = q(data.amount)
    if data.kind == "withdraw":
        balance = await _balance(session, ctx.workspace.id)
        if amount > balance:
            raise InvalidInput("O resgate é maior que o saldo da reserva.")
        amount = -amount
    movement = ReserveMovement(
        workspace_id=ctx.workspace.id,
        date=day,
        amount=amount,
        kind=data.kind,
        note=data.note or None,
        created_by=ctx.user.id,
        created_at=dt.datetime.now(dt.UTC),
    )
    session.add(movement)
    await session.flush()
    return movement


async def delete_movement(session: AsyncSession, workspace_id: uuid.UUID, movement_id: uuid.UUID) -> None:
    movement = await session.scalar(
        select(ReserveMovement).where(
            ReserveMovement.id == movement_id, ReserveMovement.workspace_id == workspace_id
        )
    )
    if movement is None:
        raise NotFound("Movimentação não encontrada.")
    if movement.amount > 0 and await _balance(session, workspace_id) - movement.amount < 0:
        raise InvalidInput("Excluir este aporte deixaria a reserva negativa. Exclua antes os resgates posteriores.")
    if movement.transaction_id and movement.transaction_original_kind:
        tx = await session.get(Transaction, movement.transaction_id)
        if tx is not None and tx.kind == "transfer":
            tx.kind = movement.transaction_original_kind  # desfaz a troca feita ao vincular
    await session.delete(movement)
    await session.flush()


# ------------------------------------------------------- saldo e vínculos


async def set_balance(session: AsyncSession, ctx: WorkspaceContext, data: SetBalanceIn) -> ReserveMovement | None:
    """Ajusta o saldo para o valor informado; a diferença entra como rendimento (ou perda)."""
    day = data.date or dt.date.today()
    current = await _balance(session, ctx.workspace.id)
    diff = q(data.balance - current)
    if diff == 0:
        return None
    has_any = await session.scalar(
        select(func.count()).select_from(ReserveMovement).where(ReserveMovement.workspace_id == ctx.workspace.id)
    )
    movement = ReserveMovement(
        workspace_id=ctx.workspace.id,
        date=day,
        amount=diff,
        kind="yield" if has_any else "opening",
        note="Rendimento/ajuste de saldo" if has_any else "Saldo inicial",
        created_by=ctx.user.id,
        created_at=dt.datetime.now(dt.UTC),
    )
    session.add(movement)
    await session.flush()
    return movement


INVESTMENT_WORDS = re.compile(
    r"\b(aplic\w*|resgat\w*|rdb|cdb|lci|lca|poupanca|invest\w*|tesouro|caixinha\w*|reserva|cofrinho\w*|"
    r"guardad\w*|porquinho|cdi|renda fixa)\b"
)
CANDIDATE_DAYS = 120


async def candidates(session: AsyncSession, workspace_id: uuid.UUID, today: dt.date | None = None) -> list[Candidate]:
    """Lançamentos recentes que podem ser aportes (saídas) ou resgates (entradas) da reserva."""
    today = today or dt.date.today()
    linked = select(ReserveMovement.transaction_id).where(ReserveMovement.transaction_id.is_not(None))
    previous = await session.scalars(
        select(Transaction.description)
        .join(ReserveMovement, ReserveMovement.transaction_id == Transaction.id)
        .where(ReserveMovement.workspace_id == workspace_id)
    )
    learned = {merchant_key(d) for d in previous}
    rows = await session.execute(
        select(Transaction, FinancialAccount.name)
        .join(FinancialAccount, FinancialAccount.id == Transaction.account_id)
        .where(
            Transaction.workspace_id == workspace_id,
            Transaction.deleted_at.is_(None),
            Transaction.date >= today - dt.timedelta(days=CANDIDATE_DAYS),
            Transaction.kind.in_(["expense", "transfer", "income", "refund"]),
            Transaction.amount != 0,
            Transaction.id.not_in(linked),
        )
        .order_by(Transaction.date.desc())
        .limit(400)
    )
    out = []
    for tx, account in rows:
        suggested = bool(INVESTMENT_WORDS.search(normalize(tx.description))) or merchant_key(tx.description) in learned
        out.append(
            Candidate(
                id=tx.id, date=tx.date, description=tx.description, amount=tx.amount, kind=tx.kind,
                account=account, suggested=suggested, direction="deposit" if tx.amount < 0 else "withdraw",
            )
        )
    out.sort(key=lambda c: (not c.suggested, -c.date.toordinal()))
    return out[:80]


async def link_transaction(session: AsyncSession, ctx: WorkspaceContext, data: LinkIn) -> ReserveMovement:
    tx = await session.scalar(
        select(Transaction).where(
            Transaction.id == data.transaction_id,
            Transaction.workspace_id == ctx.workspace.id,
            Transaction.deleted_at.is_(None),
        )
    )
    if tx is None:
        raise NotFound("Lançamento não encontrado.")
    exists = await session.scalar(select(ReserveMovement.id).where(ReserveMovement.transaction_id == tx.id))
    if exists:
        raise InvalidInput("Este lançamento já está vinculado à reserva.")
    amount = q(-tx.amount)  # saiu da conta → entrou na reserva (e vice-versa)
    if amount == 0:
        raise InvalidInput("Lançamento sem valor.")
    if amount < 0 and -amount > await _balance(session, ctx.workspace.id):
        raise InvalidInput("Esse resgate é maior que o saldo da reserva. Informe antes o saldo que você tinha.")
    original = None
    if data.as_transfer and tx.kind in ("expense", "income", "refund"):
        original = tx.kind
        tx.kind = "transfer"
    movement = ReserveMovement(
        workspace_id=ctx.workspace.id,
        date=tx.date,
        amount=amount,
        kind="deposit" if amount > 0 else "withdraw",
        transaction_id=tx.id,
        transaction_original_kind=original,
        note=data.note or tx.description[:200],
        created_by=ctx.user.id,
        created_at=dt.datetime.now(dt.UTC),
    )
    session.add(movement)
    await session.flush()
    return movement
