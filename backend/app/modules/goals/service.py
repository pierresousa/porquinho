"""Objetivos com prazo: quanto guardar por mês e se isso cabe na projeção.

- meses restantes = meses do próximo até o do prazo (mínimo 1);
- por mês = (alvo − guardado) ÷ meses restantes;
- cabe? compara a soma do "por mês" dos objetivos em andamento com a sobra média da
  projeção (ganhos − contas − parcelas − financiamentos − dia a dia) no mesmo período.
"""

import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import WorkspaceContext
from app.modules.goals.models import SavingsGoal
from app.modules.goals.schemas import GoalIn, GoalOut, GoalsOut, GoalUpdate
from app.modules.investments import service as reserve_service
from app.modules.investments.schemas import MovementIn
from app.modules.planning import service as planning
from app.shared.errors import InvalidInput, NotFound

ZERO = Decimal("0")
CENT = Decimal("0.01")
RATE = Decimal("0.0001")
TIGHT = Decimal("0.8")


def _brl(v: Decimal) -> str:
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def months_left(today: dt.date, target: dt.date) -> int:
    return max(1, (target.year - today.year) * 12 + target.month - today.month)


def _out(g: SavingsGoal, today: dt.date, in_reserve: Decimal = ZERO) -> GoalOut:
    saved = g.saved_amount + in_reserve
    remaining = max(ZERO, g.target_amount - saved)
    left = months_left(today, g.target_date)
    if remaining == 0:
        status = "achieved"
    elif g.target_date < today:
        status = "overdue"
    else:
        # Atrasado: guardou menos do que o ritmo linear desde a criação pedia.
        created = g.created_at.date() if g.created_at else today
        total_months = max(1, months_left(created, g.target_date))
        elapsed = min(total_months, max(0, months_left(created, today) if today > created else 0))
        expected = g.target_amount * Decimal(elapsed) / Decimal(total_months)
        status = "late" if saved + Decimal("0.01") < expected * Decimal("0.9") else "on_track"
    return GoalOut(
        id=g.id, name=g.name, icon=g.icon, target_amount=g.target_amount, target_date=g.target_date,
        saved_amount=saved.quantize(CENT), in_reserve=g.in_reserve, reserve_amount=in_reserve.quantize(CENT),
        remaining=remaining.quantize(CENT),
        progress=min(Decimal(1), (saved / g.target_amount)).quantize(RATE),
        months_left=left, monthly_needed=(remaining / left).quantize(CENT) if remaining else ZERO,
        status=status, achieved_at=g.achieved_at,
    )


async def overview(session: AsyncSession, ctx: WorkspaceContext, today: dt.date | None = None) -> GoalsOut:
    today = today or dt.date.today()
    rows = list(await session.scalars(
        select(SavingsGoal).where(SavingsGoal.workspace_id == ctx.workspace.id)
        .order_by(SavingsGoal.achieved_at.is_not(None), SavingsGoal.target_date)
    ))
    reserve = {k: a for k, (_, a) in (await reserve_service.goal_amounts(session, ctx.workspace.id)).items()}
    goals = [_out(g, today, reserve.get(g.id, ZERO)) for g in rows]
    active = [g for g in goals if g.status not in ("achieved", "overdue")]
    needed = sum((g.monthly_needed for g in active), ZERO).quantize(CENT)
    surplus = fits = None
    if active:
        horizon = min(12, max(g.months_left for g in active))
        proj = await planning.projection(session, ctx, months=horizon, today=today)
        has_income = any(m.income > 0 for m in proj.months)
        if has_income:
            surplus = (proj.total_net / horizon).quantize(CENT)
            fits = "yes" if needed <= surplus * TIGHT else "tight" if needed <= surplus else "no"
    if not goals:
        text = "Crie um objetivo (viagem, carro, reforma) para ver quanto guardar por mês."
    elif not active:
        text = "Nenhum objetivo em andamento."
    elif fits is None:
        text = f"Seus objetivos pedem {_brl(needed)} por mês. Cadastre sua renda para saber se cabe."
    elif fits == "yes":
        text = f"Cabe: os objetivos pedem {_brl(needed)}/mês e a projeção sobra {_brl(surplus)}/mês."
    elif fits == "tight":
        text = f"Apertado: os objetivos pedem {_brl(needed)}/mês, quase toda a sobra prevista ({_brl(surplus)}/mês)."
    else:
        text = (f"Não cabe: os objetivos pedem {_brl(needed)}/mês, mas a projeção sobra "
                f"{_brl(max(surplus, ZERO))}/mês. Estique um prazo ou reduza um valor.")
    return GoalsOut(goals=goals, monthly_needed=needed, projected_surplus=surplus, fits=fits, text=text)


async def _get(session: AsyncSession, workspace_id: uuid.UUID, goal_id: uuid.UUID) -> SavingsGoal:
    g = await session.get(SavingsGoal, goal_id)
    if g is None or g.workspace_id != workspace_id:
        raise NotFound("Objetivo não encontrado.")
    return g


async def _reserve_part(session: AsyncSession, g: SavingsGoal) -> Decimal:
    return (await reserve_service.goal_amounts(session, g.workspace_id)).get(g.id, (g, ZERO))[1]


def _check_achieved(g: SavingsGoal, in_reserve: Decimal = ZERO) -> None:
    saved = g.saved_amount + in_reserve
    if saved >= g.target_amount and g.achieved_at is None:
        g.achieved_at = dt.datetime.now(dt.UTC)
    elif saved < g.target_amount:
        g.achieved_at = None


async def create(session: AsyncSession, ctx: WorkspaceContext, data: GoalIn) -> SavingsGoal:
    if data.target_date <= dt.date.today():
        raise InvalidInput("O prazo precisa ser no futuro.")
    g = SavingsGoal(workspace_id=ctx.workspace.id, created_by=ctx.user.id, **data.model_dump())
    _check_achieved(g)
    session.add(g)
    await session.flush()
    return g


async def update(session: AsyncSession, workspace_id: uuid.UUID, goal_id: uuid.UUID, data: GoalUpdate) -> None:
    g = await _get(session, workspace_id, goal_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        if value is not None or field == "icon":
            setattr(g, field, value)
    _check_achieved(g, await _reserve_part(session, g))
    await session.flush()


async def deposit(session: AsyncSession, ctx: WorkspaceContext, goal_id: uuid.UUID, amount: Decimal) -> None:
    """Guardar/retirar. Objetivo "na reserva": vira aporte/resgate da reserva ligado ao objetivo."""
    g = await _get(session, ctx.workspace.id, goal_id)
    if g.in_reserve:
        kind = "deposit" if amount > 0 else "withdraw"
        await reserve_service.add_movement(session, ctx, MovementIn(
            kind=kind, amount=abs(amount), goal_id=g.id, note=f"Objetivo: {g.name}"[:200]))
        _check_achieved(g, await _reserve_part(session, g))
        await session.flush()
        return
    if g.saved_amount + amount < 0:
        raise InvalidInput("Não dá para retirar mais do que está guardado.")
    g.saved_amount += amount
    _check_achieved(g, await _reserve_part(session, g))
    await session.flush()


async def delete(session: AsyncSession, workspace_id: uuid.UUID, goal_id: uuid.UUID) -> None:
    await session.delete(await _get(session, workspace_id, goal_id))
    await session.flush()
