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

from app.modules.accounts.visibility import in_scope
from app.core.deps import WorkspaceContext
from app.modules.accounts.models import FinancialAccount
from app.modules.auth.models import User
from app.modules.categorization.normalizer import merchant_key
from app.modules.imports.parsing.text import normalize
from app.modules.investments.models import EmergencyReserve, ReserveMovement
from app.modules.investments.schemas import (
    ReserveGoalOut,
    HolderOut,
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
from app.shared.errors import Forbidden, InvalidInput, NotFound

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


# ------------------------------------------------------------- razão (ledger)
#
# "Saldo inicial" e "Rendimento/ajuste" são FOTOS do saldo informado pela pessoa numa data.
# Aportes e resgates com data até a foto já estão dentro dela (não somam de novo); só os
# posteriores mexem no saldo. Antes da primeira foto, o saldo é estimado de trás para frente.

EPOCH = dt.datetime(1970, 1, 1, tzinfo=dt.UTC)
END_OF_DAY = dt.datetime.max.replace(tzinfo=dt.UTC)


def _key(m: ReserveMovement) -> tuple[dt.date, dt.datetime]:
    return (m.date, m.created_at or EPOCH)


def _is_snapshot(m: ReserveMovement) -> bool:
    return m.snapshot_balance is not None


def _value(moves: list[ReserveMovement], cutoff: tuple, *, inclusive: bool = True, look_ahead: bool = True) -> Decimal:
    def before(m: ReserveMovement) -> bool:
        return _key(m) <= cutoff if inclusive else _key(m) < cutoff

    done = [m for m in moves if before(m)]
    snaps = [m for m in done if _is_snapshot(m)]
    if snaps:
        last = snaps[-1]
        return last.snapshot_balance + sum(
            (m.amount for m in done if not _is_snapshot(m) and _key(m) > _key(last)), ZERO
        )
    if look_ahead:
        future = [m for m in moves if _is_snapshot(m) and not before(m)]
        if future:
            nxt = future[0]
            return nxt.snapshot_balance - sum(
                (m.amount for m in moves if not _is_snapshot(m) and not before(m) and _key(m) <= _key(nxt)), ZERO
            )
    return sum((m.amount for m in done if not _is_snapshot(m)), ZERO)


def _groups(moves: list[ReserveMovement]) -> dict[uuid.UUID | None, list[ReserveMovement]]:
    """Cada pessoa tem sua própria parte (com suas próprias fotos de saldo)."""
    out: dict[uuid.UUID | None, list[ReserveMovement]] = {}
    for m in moves:
        out.setdefault(m.holder_id, []).append(m)
    return out


def _same_holder(moves: list[ReserveMovement], m: ReserveMovement) -> list[ReserveMovement]:
    return [x for x in moves if x.holder_id == m.holder_id]


def holder_balance(moves: list[ReserveMovement], day: dt.date | None = None) -> Decimal:
    cutoff = (day, END_OF_DAY) if day else (dt.date.max, END_OF_DAY)
    return q(_value(moves, cutoff))


def balance_at(moves: list[ReserveMovement], day: dt.date | None = None) -> Decimal:
    return q(sum((holder_balance(group, day) for group in _groups(moves).values()), ZERO))


def snapshot_effect(moves: list[ReserveMovement], snap: ReserveMovement) -> Decimal:
    """Quanto a foto acrescentou: saldo informado − saldo que essa pessoa tinha logo antes."""
    mine = _same_holder(moves, snap)
    return q(snap.snapshot_balance - _value(mine, _key(snap), inclusive=False, look_ahead=False))


def included_in(moves: list[ReserveMovement], flow: ReserveMovement) -> dt.date | None:
    later = [m for m in _same_holder(moves, flow) if _is_snapshot(m) and _key(m) > _key(flow)]
    return later[0].date if later else None


def _after_last_snapshot(moves: list[ReserveMovement], day: dt.date) -> bool:
    """Uma movimentação criada agora com essa data entra depois da última foto do saldo?"""
    snaps = [m for m in moves if _is_snapshot(m)]
    return not snaps or (day, dt.datetime.now(dt.UTC)) > _key(snaps[-1])


def _of(moves: list[ReserveMovement], user_id: uuid.UUID) -> list[ReserveMovement]:
    return [m for m in moves if m.holder_id == user_id]


async def _moves(session: AsyncSession, workspace_id: uuid.UUID) -> list[ReserveMovement]:
    rows = await session.scalars(
        select(ReserveMovement).where(ReserveMovement.workspace_id == workspace_id)
    )
    return sorted(rows, key=_key)


async def summary(
    session: AsyncSession, workspace_id: uuid.UUID, today: dt.date | None = None, viewer_id: uuid.UUID | None = None
) -> ReserveOut:
    today = today or dt.date.today()
    reserve = await _settings(session, workspace_id)
    monthly, used = await average_expense(
        session, workspace_id, today, months=EXPENSE_WINDOW_MONTHS, include_installments=True
    )
    moves = await _moves(session, workspace_id)
    balance = balance_at(moves)
    goal_rows = await goal_amounts(session, workspace_id)
    earmarked = q(min(balance, sum((a for _, a in goal_rows.values()), ZERO))) if balance > 0 else ZERO
    free = q(balance - earmarked)

    if reserve.target_amount_override is not None:
        target = q(reserve.target_amount_override)
    elif monthly > 0:
        target = q(monthly * reserve.target_months)
    else:
        target = None

    # A meta de emergência conta só a parte livre: o que está separado para objetivos tem destino.
    progress = (free / target).quantize(RATIO) if target else None
    covered = (free / monthly).quantize(Decimal("0.1")) if monthly > 0 else None
    if target is None:
        status = "no_target"
    elif free >= target:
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
    effects = {m.id: snapshot_effect(moves, m) for m in moves if _is_snapshot(m)}
    holder_ids = {m.holder_id for m in moves if m.holder_id}
    names = (
        {u.id: u.name for u in await session.scalars(select(User).where(User.id.in_(holder_ids)))}
        if holder_ids
        else {}
    )

    def holder_name(user_id: uuid.UUID | None) -> str:
        return names.get(user_id, "Ex-membro") if user_id else "Sem dono"

    movements = [
        MovementOut(
            id=m.id, date=m.date, amount=effects.get(m.id, m.amount), kind=m.kind, note=m.note, created_by=name,
            holder_id=m.holder_id, holder_name=holder_name(m.holder_id),
            mine=viewer_id is not None and m.holder_id == viewer_id,
            snapshot_balance=m.snapshot_balance,
            included_in=None if _is_snapshot(m) else included_in(moves, m),
            goal_id=m.goal_id,
            goal_name=goal_rows[m.goal_id][0].name if m.goal_id in goal_rows else None,
            transaction=(
                LinkedTransaction(id=tx.id, date=tx.date, description=tx.description, amount=tx.amount,
                                  account=account or "")
                if tx is not None
                else None
            ),
        )
        for m, name, tx, account in rows
    ]
    total_yield = sum((v for m in moves if m.kind == "yield" for v in [effects[m.id]]), ZERO)
    total_saved = sum((effects[m.id] if _is_snapshot(m) else m.amount for m in moves if m.kind != "yield"), ZERO)

    holders = []
    for holder_id, group in _groups(moves).items():
        part = holder_balance(group)
        holders.append(
            HolderOut(
                user_id=holder_id,
                name=holder_name(holder_id),
                is_me=viewer_id is not None and holder_id == viewer_id,
                balance=part,
                share=(part / balance).quantize(RATIO) if balance > 0 else None,
                saved=q(sum((effects[m.id] if _is_snapshot(m) else m.amount for m in group if m.kind != "yield"), ZERO)),
                yield_total=q(sum((effects[m.id] for m in group if m.kind == "yield"), ZERO)),
                last_update=max((m.date for m in group), default=None),
            )
        )
    holders.sort(key=lambda h: (not h.is_me, -h.balance))

    history = []
    start = add_months(first_of_month(today), -(HISTORY_MONTHS - 1))
    for k in range(HISTORY_MONTHS):
        month = add_months(start, k)
        month_end = add_months(month, 1) - dt.timedelta(days=1)
        history.append(BalancePoint(month=month_key(month), balance=balance_at(moves, month_end)))

    return ReserveOut(
        target_months=reserve.target_months,
        target_amount_override=reserve.target_amount_override,
        monthly_expense=monthly,
        expense_months_used=used,
        target_amount=target,
        balance=balance,
        progress=progress,
        months_covered=covered,
        remaining=max(target - free, ZERO) if target is not None else None,
        status=status,
        movements=movements,
        history=history,
        holders=holders,
        total_deposited=q(total_saved),
        total_yield=q(total_yield),
        earmarked=earmarked,
        free_balance=free,
        goals=[ReserveGoalOut(id=g.id, name=g.name, icon=g.icon, amount=q(a))
               for g, a in goal_rows.values() if a > 0],
    )


async def goal_amounts(session: AsyncSession, workspace_id: uuid.UUID) -> dict:
    """{goal_id: (objetivo, quanto da reserva está separado para ele)} — aportes − resgates ligados."""
    from app.modules.goals.models import SavingsGoal

    rows = await session.execute(
        select(SavingsGoal, func.coalesce(func.sum(ReserveMovement.amount), 0))
        .join(ReserveMovement, ReserveMovement.goal_id == SavingsGoal.id)
        .where(SavingsGoal.workspace_id == workspace_id)
        .group_by(SavingsGoal.id)
    )
    return {g.id: (g, Decimal(a)) for g, a in rows}


async def _check_goal(session: AsyncSession, workspace_id: uuid.UUID, goal_id: uuid.UUID | None,
                      amount: Decimal) -> None:
    if goal_id is None:
        return
    from app.modules.goals.models import SavingsGoal

    goal = await session.get(SavingsGoal, goal_id)
    if goal is None or goal.workspace_id != workspace_id:
        raise NotFound("Objetivo não encontrado.")
    if amount < 0:
        current = (await goal_amounts(session, workspace_id)).get(goal_id, (goal, ZERO))[1]
        if -amount > current:
            raise InvalidInput("O resgate é maior do que o objetivo tem na reserva.")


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
        mine = _of(await _moves(session, ctx.workspace.id), ctx.user.id)
        if _after_last_snapshot(mine, day) and amount > holder_balance(mine):
            raise InvalidInput("O resgate é maior que a sua parte da reserva.")
        amount = -amount
    await _check_goal(session, ctx.workspace.id, data.goal_id, amount)
    movement = ReserveMovement(
        workspace_id=ctx.workspace.id,
        holder_id=ctx.user.id,
        date=day,
        amount=amount,
        kind=data.kind,
        goal_id=data.goal_id,
        note=data.note or None,
        created_by=ctx.user.id,
        created_at=dt.datetime.now(dt.UTC),
    )
    session.add(movement)
    await session.flush()
    return movement


async def delete_movement(session: AsyncSession, ctx: WorkspaceContext, movement_id: uuid.UUID) -> None:
    workspace_id = ctx.workspace.id
    movement = await session.scalar(
        select(ReserveMovement).where(
            ReserveMovement.id == movement_id, ReserveMovement.workspace_id == workspace_id
        )
    )
    if movement is None:
        raise NotFound("Movimentação não encontrada.")
    if movement.holder_id is not None and movement.holder_id != ctx.user.id:
        raise Forbidden("Cada pessoa altera só a própria parte da reserva.")
    others = [m for m in _same_holder(await _moves(session, workspace_id), movement) if m.id != movement.id]
    if holder_balance(others) < 0:
        raise InvalidInput("Excluir este aporte deixaria a reserva negativa. Exclua antes os resgates posteriores.")
    if movement.transaction_id and movement.transaction_original_kind:
        tx = await session.get(Transaction, movement.transaction_id)
        if tx is not None and tx.kind in ("transfer", "investment"):
            tx.kind = movement.transaction_original_kind  # desfaz a troca feita ao vincular
            tx.investment_action = None
    await session.delete(movement)
    await session.flush()


# ------------------------------------------------------- saldo e vínculos


async def set_balance(session: AsyncSession, ctx: WorkspaceContext, data: SetBalanceIn) -> ReserveMovement | None:
    """Ajusta o saldo para o valor informado; a diferença entra como rendimento (ou perda)."""
    day = data.date or dt.date.today()
    moves = _of(await _moves(session, ctx.workspace.id), ctx.user.id)  # só a parte de quem informa
    current = holder_balance(moves, day)
    diff = q(data.balance - current)
    if diff == 0 and moves:
        return None
    has_any = bool(moves)
    movement = ReserveMovement(
        workspace_id=ctx.workspace.id,
        holder_id=ctx.user.id,
        date=day,
        amount=diff,
        snapshot_balance=q(data.balance),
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
            in_scope(workspace_id),
            Transaction.deleted_at.is_(None),
            Transaction.date >= today - dt.timedelta(days=CANDIDATE_DAYS),
            Transaction.kind.in_(["expense", "transfer", "investment", "income", "refund"]),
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
            in_scope(ctx.workspace.id),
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
    mine = _of(await _moves(session, ctx.workspace.id), ctx.user.id)
    if amount < 0 and _after_last_snapshot(mine, tx.date) and -amount > holder_balance(mine):
        raise InvalidInput("Esse resgate é maior que a sua parte da reserva. Informe antes o saldo que você tinha.")
    await _check_goal(session, ctx.workspace.id, data.goal_id, amount)
    original = None
    if data.as_transfer and tx.kind in ("expense", "income", "refund"):
        original = tx.kind
        # Guardar ou resgatar da reserva é investimento: sai das despesas e dos ganhos.
        tx.kind = "investment"
        tx.investment_action = "application" if tx.amount < 0 else "redemption"
    movement = ReserveMovement(
        workspace_id=ctx.workspace.id,
        date=tx.date,
        amount=amount,
        kind="deposit" if amount > 0 else "withdraw",
        holder_id=ctx.user.id,
        transaction_id=tx.id,
        transaction_original_kind=original,
        goal_id=data.goal_id,
        note=data.note or tx.description[:200],
        created_by=ctx.user.id,
        created_at=dt.datetime.now(dt.UTC),
    )
    session.add(movement)
    await session.flush()
    return movement
