"""Caixinhas (fundos para gastos que vão acontecer: manutenção da casa, carro, presentes…).

- Guardar = despesa do mês, lançada na conta virtual "Caixinhas" com a categoria "Caixinhas".
- Retirar sem gastar = estorno nessa mesma conta (devolve ao mês).
- Gasto de uma categoria da caixinha (a partir da data de início) vira kind "fund": sai da caixinha e
  fica fora dos totais do mês, dos orçamentos e da meta. Dá para tirar ou incluir à mão por lançamento.
- Saldo = guardado − retirado − gasto; pode ficar negativo.
"""

import datetime as dt
import uuid
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import WorkspaceContext
from app.modules.accounts.models import FinancialAccount
from app.modules.categories.models import Category
from app.modules.envelopes.models import Envelope, EnvelopeCategory
from app.modules.envelopes.schemas import (
    EnvelopeCategoryOut,
    EnvelopeIn,
    EnvelopeMoveOut,
    EnvelopeOut,
    EnvelopesOut,
    EnvelopeUpdate,
    MoveIn,
)
from app.modules.transactions.models import Transaction
from app.shared.errors import Conflict, InvalidInput, NotFound

ZERO = Decimal("0")
CENT = Decimal("0.01")
ACCOUNT_NAME = "Caixinhas"
CATEGORY_NAME = "Caixinhas"


def q(v: Decimal) -> Decimal:
    return v.quantize(CENT)


# ---------------------------------------------------------------- infraestrutura (conta e categoria)

async def envelope_account(session: AsyncSession, ws: uuid.UUID, user_id: uuid.UUID | None = None,
                           create: bool = True) -> FinancialAccount | None:
    acc = await session.scalar(select(FinancialAccount).where(
        FinancialAccount.workspace_id == ws, FinancialAccount.type == "envelope"))
    if acc is None and create:
        acc = FinancialAccount(id=uuid.uuid4(), workspace_id=ws, name=ACCOUNT_NAME, type="envelope",
                               institution="other", created_by=user_id)
        session.add(acc)
        await session.flush()
    return acc


async def _category(session: AsyncSession, ws: uuid.UUID) -> Category:
    cat = await session.scalar(select(Category).where(
        Category.workspace_id == ws, Category.kind == "expense", Category.name == CATEGORY_NAME))
    if cat is None:
        cat = Category(id=uuid.uuid4(), workspace_id=ws, kind="expense", name=CATEGORY_NAME, icon="🐷",
                       color="#e8477f", is_system=True)
        session.add(cat)
        await session.flush()
    return cat


# ---------------------------------------------------------------- regra por categoria

async def _mapping(session: AsyncSession, ws: uuid.UUID) -> dict[uuid.UUID, Envelope]:
    rows = await session.execute(
        select(EnvelopeCategory.category_id, Envelope)
        .join(Envelope, Envelope.id == EnvelopeCategory.envelope_id)
        .where(EnvelopeCategory.workspace_id == ws, Envelope.archived_at.is_(None))
    )
    return {cid: env for cid, env in rows}


def _decide(t: Transaction, mapping: dict[uuid.UUID, Envelope], virtual_account: uuid.UUID | None) -> None:
    if t.envelope_locked or t.account_id == virtual_account or t.kind not in ("expense", "fund"):
        return
    env = mapping.get(t.category_id) if t.category_id else None
    if env is not None and t.date >= env.start_date:
        t.kind, t.envelope_id = "fund", env.id
    elif t.kind == "fund":
        t.kind, t.envelope_id = "expense", None


async def apply(session: AsyncSession, ws: uuid.UUID, txs: list[Transaction]) -> None:
    """Aplica a regra automática a lançamentos recém-criados ou editados."""
    if not txs:
        return
    mapping = await _mapping(session, ws)
    if not mapping and not any(t.kind == "fund" for t in txs):
        return
    acc = await envelope_account(session, ws, create=False)
    for t in txs:
        _decide(t, mapping, acc.id if acc else None)
    await session.flush()


async def reapply_all(session: AsyncSession, ws: uuid.UUID) -> None:
    """Depois de mudar categorias ou data de início de uma caixinha."""
    txs = list(await session.scalars(select(Transaction).where(
        Transaction.workspace_id == ws, Transaction.deleted_at.is_(None),
        Transaction.kind.in_(("expense", "fund")), Transaction.envelope_locked.is_(False),
    )))
    await apply(session, ws, txs)


async def set_transaction(session: AsyncSession, ws: uuid.UUID, tx: Transaction,
                          envelope_id: uuid.UUID | None, auto: bool) -> None:
    acc = await envelope_account(session, ws, create=False)
    if acc and tx.account_id == acc.id:
        raise InvalidInput("Este lançamento é um depósito ou retirada da caixinha.")
    if tx.kind not in ("expense", "fund"):
        raise InvalidInput("Só despesas podem sair de uma caixinha.")
    if tx.workspace_id != ws:
        raise InvalidInput("Esta conta é de outro espaço: as caixinhas de lá é que valem para ela.")
    if auto:
        tx.envelope_locked = False
        tx.kind, tx.envelope_id = "expense", None
        await apply(session, ws, [tx])
        return
    if envelope_id is not None:
        await _get(session, ws, envelope_id)
    tx.envelope_locked = True
    tx.kind, tx.envelope_id = ("fund", envelope_id) if envelope_id else ("expense", None)
    await session.flush()


# ---------------------------------------------------------------- CRUD

async def _get(session: AsyncSession, ws: uuid.UUID, envelope_id: uuid.UUID) -> Envelope:
    env = await session.get(Envelope, envelope_id)
    if env is None or env.workspace_id != ws or env.archived_at is not None:
        raise NotFound("Caixinha não encontrada.")
    return env


async def _set_categories(session: AsyncSession, ws: uuid.UUID, env: Envelope, ids: list[uuid.UUID]) -> None:
    ids = list(dict.fromkeys(ids))
    if ids:
        cats = list(await session.scalars(select(Category).where(Category.id.in_(ids))))
        if len(cats) != len(ids) or any(c.workspace_id not in (None, ws) or c.kind != "expense" for c in cats):
            raise InvalidInput("Escolha categorias de despesa.")
        if any(c.name == CATEGORY_NAME and c.workspace_id == ws for c in cats):
            raise InvalidInput("A categoria Caixinhas não pode sair de uma caixinha.")
        taken = await session.execute(
            select(Category.name, Envelope.name)
            .join(EnvelopeCategory, EnvelopeCategory.category_id == Category.id)
            .join(Envelope, Envelope.id == EnvelopeCategory.envelope_id)
            .where(EnvelopeCategory.workspace_id == ws, EnvelopeCategory.category_id.in_(ids),
                   EnvelopeCategory.envelope_id != env.id, Envelope.archived_at.is_(None))
        )
        clash = taken.first()
        if clash:
            raise Conflict(f"A categoria {clash[0]} já é da caixinha {clash[1]}.")
    await session.execute(delete(EnvelopeCategory).where(EnvelopeCategory.envelope_id == env.id))
    for cid in ids:
        session.add(EnvelopeCategory(envelope_id=env.id, category_id=cid, workspace_id=ws))
    await session.flush()


def _check_target_date(target_amount: Decimal | None, target_date: dt.date | None) -> None:
    if target_date is None:
        return
    if not target_amount:
        raise InvalidInput("Para ter uma data, informe também o valor que quer juntar.")
    if target_date < dt.date.today().replace(day=1):
        raise InvalidInput("A data para chegar no valor precisa ser deste mês em diante.")


def _months_left(today: dt.date, target: dt.date) -> int:
    """Meses de hoje até a data, contando o mês atual e o da data (mínimo 1)."""
    return max(1, (target.year - today.year) * 12 + target.month - today.month + 1)


async def create(session: AsyncSession, ctx: WorkspaceContext, data: EnvelopeIn) -> None:
    ws = ctx.workspace.id
    _check_target_date(data.target_amount, data.target_date)
    env = Envelope(id=uuid.uuid4(), workspace_id=ws, created_by=ctx.user.id, name=data.name, icon=data.icon,
                   target_amount=data.target_amount, monthly_amount=data.monthly_amount,
                   target_date=data.target_date,
                   start_date=data.start_date or dt.date.today().replace(day=1))
    session.add(env)
    await session.flush()
    await _set_categories(session, ws, env, data.category_ids)
    await reapply_all(session, ws)


async def update(session: AsyncSession, ctx: WorkspaceContext, envelope_id: uuid.UUID, data: EnvelopeUpdate) -> None:
    ws = ctx.workspace.id
    env = await _get(session, ws, envelope_id)
    changes = data.model_dump(exclude_unset=True)
    for field in ("name", "icon", "start_date"):
        if field in changes and (changes[field] is not None or field == "icon"):
            setattr(env, field, changes[field])
    for field in ("target_amount", "monthly_amount"):
        if field in changes:
            setattr(env, field, changes[field] or None)
    if "target_date" in changes:
        env.target_date = changes["target_date"]
    if env.target_amount is None:
        env.target_date = None  # sem alvo, a data não faz sentido
    if "target_date" in changes:
        _check_target_date(env.target_amount, env.target_date)
    if data.category_ids is not None:
        await _set_categories(session, ws, env, data.category_ids)
    await session.flush()
    if data.category_ids is not None or "start_date" in changes:
        await reapply_all(session, ws)


async def archive(session: AsyncSession, ctx: WorkspaceContext, envelope_id: uuid.UUID) -> None:
    """Encerrar: saldo positivo volta para o mês (retirada); os gastos que ela pagou continuam fora do mês."""
    ws = ctx.workspace.id
    env = await _get(session, ws, envelope_id)
    balance = (await balances(session, ws)).get(env.id, ZERO)
    if balance > 0:
        await move(session, ctx, env.id, MoveIn(amount=q(balance), note="Caixinha encerrada"), withdraw=True)
    await session.execute(delete(EnvelopeCategory).where(EnvelopeCategory.envelope_id == env.id))
    env.archived_at = dt.datetime.now(dt.UTC)
    await session.flush()


async def purge(session: AsyncSession, ctx: WorkspaceContext, envelope_id: uuid.UUID) -> None:
    """Excluir de vez (ex.: criada por engano): como se a caixinha nunca tivesse existido.

    O que foi guardado e retirado nela é apagado (some dos meses); os gastos que ela pagou
    voltam a ser despesas comuns, nos meses deles. Os lançamentos do extrato não são apagados.
    """
    ws = ctx.workspace.id
    env = await session.get(Envelope, envelope_id)
    if env is None or env.workspace_id != ws:
        raise NotFound("Caixinha não encontrada.")
    acc = await envelope_account(session, ws, create=False)
    now = dt.datetime.now(dt.UTC)
    for t in await session.scalars(select(Transaction).where(Transaction.envelope_id == env.id)):
        if acc is not None and t.account_id == acc.id:
            if t.deleted_at is None:
                t.deleted_at = now  # guardou / retirou
        elif t.kind == "fund":
            t.kind = "expense"
        t.envelope_id = None
        t.envelope_locked = False
    await session.execute(delete(EnvelopeCategory).where(EnvelopeCategory.envelope_id == env.id))
    await session.flush()
    await session.delete(env)
    await session.flush()


async def move(session: AsyncSession, ctx: WorkspaceContext, envelope_id: uuid.UUID, data: MoveIn,
               withdraw: bool = False) -> None:
    """Guardar (despesa do mês) ou retirar sem gastar (estorno, volta para o mês)."""
    ws = ctx.workspace.id
    env = await _get(session, ws, envelope_id)
    acc = await envelope_account(session, ws, ctx.user.id)
    cat = await _category(session, ws)
    label = f"Caixinha {env.name}" + (" · retirada" if withdraw else "")
    if data.note:
        label += f" · {data.note}"
    session.add(Transaction(
        id=uuid.uuid4(), workspace_id=ws, account_id=acc.id, category_id=cat.id, created_by=ctx.user.id,
        date=data.date or dt.date.today(), amount=data.amount if withdraw else -data.amount,
        kind="refund" if withdraw else "expense", description=label[:200], categorization_source="manual",
        envelope_id=env.id, envelope_locked=True,
    ))
    await session.flush()


# ---------------------------------------------------------------- saldos e visão

async def _movements(session: AsyncSession, ws: uuid.UUID) -> list[Transaction]:
    return list(await session.scalars(select(Transaction).where(
        Transaction.workspace_id == ws, Transaction.deleted_at.is_(None), Transaction.envelope_id.is_not(None),
    ).order_by(Transaction.date.desc(), Transaction.created_at.desc())))


def _effect(t: Transaction, virtual_account: uuid.UUID | None) -> tuple[str, Decimal]:
    if t.account_id == virtual_account:
        return ("withdraw" if t.amount > 0 else "deposit"), -t.amount
    return "spend", t.amount  # gasto pago pela caixinha (negativo); estorno dele (positivo) volta


async def balances(session: AsyncSession, ws: uuid.UUID) -> dict[uuid.UUID, Decimal]:
    acc = await envelope_account(session, ws, create=False)
    out: dict[uuid.UUID, Decimal] = defaultdict(lambda: ZERO)
    for t in await _movements(session, ws):
        out[t.envelope_id] += _effect(t, acc.id if acc else None)[1]
    return dict(out)


async def total_balance(session: AsyncSession, ws: uuid.UUID) -> Decimal:
    active = set(await session.scalars(select(Envelope.id).where(Envelope.workspace_id == ws,
                                                                  Envelope.archived_at.is_(None))))
    return q(sum((v for k, v in (await balances(session, ws)).items() if k in active), ZERO))


async def overview(session: AsyncSession, ws: uuid.UUID, today: dt.date | None = None) -> EnvelopesOut:
    today = today or dt.date.today()
    month = today.replace(day=1)
    envs = list(await session.scalars(select(Envelope).where(
        Envelope.workspace_id == ws, Envelope.archived_at.is_(None)).order_by(Envelope.created_at)))
    cats = await session.execute(
        select(EnvelopeCategory.envelope_id, Category)
        .join(Category, Category.id == EnvelopeCategory.category_id)
        .where(EnvelopeCategory.workspace_id == ws)
    )
    by_env: dict[uuid.UUID, list[Category]] = defaultdict(list)
    for eid, c in cats:
        by_env[eid].append(c)
    acc = await envelope_account(session, ws, create=False)
    virtual = acc.id if acc else None
    moves: dict[uuid.UUID, list[Transaction]] = defaultdict(list)
    for t in await _movements(session, ws):
        moves[t.envelope_id].append(t)

    out = []
    for e in envs:
        balance = deposited = spent = ZERO
        recent = []
        for t in moves.get(e.id, []):
            kind, effect = _effect(t, virtual)
            balance += effect
            if t.date >= month:
                if kind == "deposit":
                    deposited += effect
                elif kind == "withdraw":
                    deposited += effect
                else:
                    spent -= effect
            if len(recent) < 8:
                note = None
                if kind != "spend":
                    extra = [p for p in t.description.split(" · ")[1:] if p != "retirada"]
                    note = " · ".join(extra) or None
                recent.append(EnvelopeMoveOut(id=t.id, date=t.date, kind=kind, description=t.description,
                                              amount=q(effect), note=note))
        # Com data: quanto guardar por mês, contando do saldo antes deste mês até o mês da data.
        months_left = needed = on_track = None
        if e.target_date and e.target_amount:
            months_left = _months_left(today, e.target_date)
            remaining = max(ZERO, e.target_amount - (balance - deposited))
            needed = q(remaining / months_left)
            on_track = e.monthly_amount >= needed if e.monthly_amount else None
        suggestion = e.monthly_amount or needed
        missing = max(ZERO, suggestion - deposited) if suggestion else ZERO
        out.append(EnvelopeOut(
            target_date=e.target_date, months_left=months_left, needed_per_month=needed, on_track=on_track,
            id=e.id, name=e.name, icon=e.icon, target_amount=e.target_amount, monthly_amount=e.monthly_amount,
            start_date=e.start_date,
            categories=[EnvelopeCategoryOut(id=c.id, name=c.name, icon=c.icon) for c in by_env.get(e.id, [])],
            balance=q(balance),
            progress=(balance / e.target_amount).quantize(Decimal("0.0001")) if e.target_amount else None,
            deposited_this_month=q(deposited), spent_this_month=q(spent), missing_this_month=q(missing),
            recent=recent,
        ))
    return EnvelopesOut(envelopes=out, total_balance=q(sum((e.balance for e in out), ZERO)),
                        missing_this_month=q(sum((e.missing_this_month for e in out), ZERO)))


async def _own_move(session: AsyncSession, ws: uuid.UUID, envelope_id: uuid.UUID, tx_id: uuid.UUID) -> Transaction:
    acc = await envelope_account(session, ws, create=False)
    tx = await session.get(Transaction, tx_id)
    if (tx is None or acc is None or tx.workspace_id != ws or tx.account_id != acc.id
            or tx.envelope_id != envelope_id or tx.deleted_at is not None):
        raise NotFound("Movimentação não encontrada.")
    return tx


async def update_move(session: AsyncSession, ctx: WorkspaceContext, envelope_id: uuid.UUID, tx_id: uuid.UUID,
                      data: MoveIn) -> None:
    """Corrigir valor, data ou observação de um "guardei"/"retirei"."""
    ws = ctx.workspace.id
    env = await _get(session, ws, envelope_id)
    tx = await _own_move(session, ws, envelope_id, tx_id)
    withdraw = tx.amount > 0
    tx.amount = data.amount if withdraw else -data.amount
    if data.date:
        tx.date = data.date
    label = f"Caixinha {env.name}" + (" · retirada" if withdraw else "")
    if data.note:
        label += f" · {data.note}"
    tx.description = label[:200]
    await session.flush()


async def delete_move(session: AsyncSession, ctx: WorkspaceContext, envelope_id: uuid.UUID, tx_id: uuid.UUID) -> None:
    tx = await _own_move(session, ctx.workspace.id, envelope_id, tx_id)
    tx.deleted_at = dt.datetime.now(dt.UTC)
    await session.flush()
