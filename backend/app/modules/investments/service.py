"""Reserva de emergência.

Meta = meses de cobertura × gasto mensal médio (últimos 6 meses completos,
incluindo parcelas), ou um valor fixo definido pelo usuário.
"""

import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import WorkspaceContext
from app.modules.auth.models import User
from app.modules.investments.models import EmergencyReserve, ReserveMovement
from app.modules.investments.schemas import (
    BalancePoint,
    MovementIn,
    MovementOut,
    ReserveOut,
    ReserveSettingsIn,
)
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
        select(ReserveMovement, User.name)
        .outerjoin(User, User.id == ReserveMovement.created_by)
        .where(ReserveMovement.workspace_id == workspace_id)
        .order_by(ReserveMovement.date.desc(), ReserveMovement.created_at.desc())
        .limit(50)
    )
    movements = [
        MovementOut(id=m.id, date=m.date, amount=m.amount, note=m.note, created_by=name) for m, name in rows
    ]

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
    await session.delete(movement)
    await session.flush()
