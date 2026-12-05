"""Divisão de despesas entre amigos e famílias (estilo Splitwise).

- Cada "parte" é uma pessoa ou uma família. A família entra com o número de pessoas
  indicadas (todas contam na divisão), mas paga e recebe por uma pessoa só: quem a cadastrou.
- Quem é convidado entra SÓ no grupo de divisão, nunca no workspace de quem convidou.
- Quem pode ver/lançar: o "principal" de cada parte e os membros do grupo do Porquinho
  daquela família (ex.: a esposa lança pela família).
"""

import datetime as dt
import uuid
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_token, new_refresh_token
from app.modules.auth.models import User
from app.modules.splits.engine import CENT, ZERO, settle, split_amount
from app.modules.splits.models import SplitExpense, SplitGroup, SplitInvite, SplitParticipant, SplitPayment
from app.modules.splits.schemas import (
    ExpenseIn,
    ExpenseOut,
    HouseholdIn,
    InvitePublicOut,
    JoinOptionOut,
    MemberOut,
    ParticipantOut,
    PaymentIn,
    PaymentOut,
    SettlementOut,
    SplitDetail,
    SplitIn,
    SplitSummary,
    SplitUpdate,
)
from app.modules.workspaces.models import Workspace, WorkspaceMember
from app.shared.errors import Conflict, Forbidden, InvalidInput, NotFound

INVITE_TTL = dt.timedelta(days=14)


def _now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


async def _my_workspaces(session: AsyncSession, user_id: uuid.UUID) -> set[uuid.UUID]:
    return set(await session.scalars(select(WorkspaceMember.workspace_id).where(WorkspaceMember.user_id == user_id)))


async def _members(session: AsyncSession, workspace_id: uuid.UUID) -> list[User]:
    return list(
        await session.scalars(
            select(User)
            .join(WorkspaceMember, WorkspaceMember.user_id == User.id)
            .where(WorkspaceMember.workspace_id == workspace_id)
            .order_by(WorkspaceMember.joined_at)
        )
    )


async def _household(
    session: AsyncSession, user: User, workspace: Workspace, member_ids: list[uuid.UUID] | None
) -> list[dict]:
    """Membros da família escolhidos (o principal entra sempre)."""
    everyone = await _members(session, workspace.id)
    by_id = {u.id: u for u in everyone}
    if user.id not in by_id:
        raise Forbidden("Você não faz parte desse grupo.")
    wanted = set(member_ids or by_id) | {user.id}
    unknown = wanted - set(by_id)
    if unknown:
        raise InvalidInput("Escolha só pessoas que fazem parte do grupo da família.")
    return [{"user_id": str(u.id), "name": u.name} for u in everyone if u.id in wanted]


async def _people(
    session: AsyncSession, user: User, workspace: Workspace | None, data: HouseholdIn
) -> tuple[list[dict], int]:
    """Quem a parte representa: você (ou a família escolhida) + acompanhantes sem conta."""
    if workspace is not None:
        members = await _household(session, user, workspace, data.member_ids)
    else:
        members = [{"user_id": str(user.id), "name": user.name}]
    members += [{"user_id": None, "name": name} for name in data.companions]
    if len(members) > 30:
        raise InvalidInput("Uma parte pode representar no máximo 30 pessoas.")
    return members, len(members)


def _expense_among(e: SplitExpense, all_ids: list[uuid.UUID]) -> list[uuid.UUID]:
    """Lista vazia = todos (inclusive quem entrou depois da despesa)."""
    return [uuid.UUID(str(x)) for x in e.among] if e.among else list(all_ids)


# ------------------------------------------------------------------ carregar


@dataclass
class Loaded:
    group: SplitGroup
    participants: list[SplitParticipant]
    expenses: list[SplitExpense]
    payments: list[SplitPayment]
    me: SplitParticipant | None
    my_workspaces: set[uuid.UUID]


async def _load(session: AsyncSession, user: User, split_id: uuid.UUID) -> Loaded:
    group = await session.get(SplitGroup, split_id)
    if group is None:
        raise NotFound("Divisão não encontrada.")
    participants = list(
        await session.scalars(
            select(SplitParticipant)
            .where(SplitParticipant.split_group_id == split_id)
            .order_by(SplitParticipant.joined_at, SplitParticipant.id)
        )
    )
    mine = await _my_workspaces(session, user.id)
    me = next((p for p in participants if p.user_id == user.id), None) or next(
        (p for p in participants if p.household_workspace_id in mine), None
    )
    if me is None and group.workspace_id not in mine:
        raise NotFound("Divisão não encontrada.")
    expenses = list(
        await session.scalars(
            select(SplitExpense)
            .where(SplitExpense.split_group_id == split_id)
            .order_by(SplitExpense.date.desc(), SplitExpense.created_at.desc())
        )
    )
    payments = list(
        await session.scalars(
            select(SplitPayment)
            .where(SplitPayment.split_group_id == split_id)
            .order_by(SplitPayment.date.desc(), SplitPayment.created_at.desc())
        )
    )
    return Loaded(group, participants, expenses, payments, me, mine)


def _is_owner(data: Loaded, user: User) -> bool:
    return data.group.created_by == user.id


def _require_open(data: Loaded) -> None:
    if data.group.status != "open":
        raise InvalidInput("Esta divisão está encerrada. Reabra para fazer mudanças.")


def _require_participant(data: Loaded) -> SplitParticipant:
    if data.me is None:
        raise Forbidden("Só quem participa da divisão pode fazer isso.")
    return data.me


# ------------------------------------------------------------------ contas


def _compute(data: Loaded):
    weights = {p.id: p.weight for p in data.participants}
    paid: dict[uuid.UUID, Decimal] = defaultdict(lambda: ZERO)
    share: dict[uuid.UUID, Decimal] = defaultdict(lambda: ZERO)
    flow: dict[uuid.UUID, Decimal] = defaultdict(lambda: ZERO)
    expense_shares = {}
    all_ids = [p.id for p in data.participants]
    for e in data.expenses:
        among = _expense_among(e, all_ids)
        parts = split_amount(e.amount, [(pid, weights[pid]) for pid in among if pid in weights])
        expense_shares[e.id] = parts
        paid[e.paid_by] += e.amount
        for pid, value in parts.items():
            share[pid] += value
    for pay in data.payments:
        flow[pay.from_participant] += pay.amount
        flow[pay.to_participant] -= pay.amount
    nets = {p.id: (paid[p.id] - share[p.id] + flow[p.id]).quantize(CENT) for p in data.participants}
    return paid, share, nets, expense_shares


async def _names(session: AsyncSession, ids: set[uuid.UUID | None]) -> dict[uuid.UUID, str]:
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return {u.id: u.name for u in await session.scalars(select(User).where(User.id.in_(ids)))}


def _summary_fields(data: Loaded, workspace_name: str, nets: dict) -> dict:
    total = sum((e.amount for e in data.expenses), ZERO)
    return dict(
        id=data.group.id,
        name=data.group.name,
        status=data.group.status,
        workspace_name=workspace_name,
        people=sum(p.weight for p in data.participants),
        parties=len(data.participants),
        total_spent=total,
        my_net=nets.get(data.me.id) if data.me else None,
        updated_at=data.group.updated_at or data.group.created_at,
    )


async def detail(session: AsyncSession, user: User, split_id: uuid.UUID) -> SplitDetail:
    data = await _load(session, user, split_id)
    paid, share, nets, expense_shares = _compute(data)
    by_id = {p.id: p for p in data.participants}
    names = await _names(
        session, {data.group.created_by, *(e.created_by for e in data.expenses)}
    )
    workspace = await session.get(Workspace, data.group.workspace_id)
    owner = _is_owner(data, user)
    me_id = data.me.id if data.me else None

    def pname(pid: uuid.UUID) -> str:
        p = by_id.get(pid)
        return p.display_name if p else "Parte removida"

    people = sum(p.weight for p in data.participants)
    total = sum((e.amount for e in data.expenses), ZERO)
    return SplitDetail(
        **_summary_fields(data, workspace.name if workspace else "", nets),
        is_owner=owner,
        my_participant_id=me_id,
        created_by_name=names.get(data.group.created_by),
        per_person=(total / people).quantize(CENT) if people else None,
        participants=[
            ParticipantOut(
                id=p.id,
                name=p.display_name,
                user_id=p.user_id,
                weight=p.weight,
                household=p.household_workspace_id is not None,
                household_workspace_id=p.household_workspace_id,
                members=[MemberOut(user_id=m.get("user_id"), name=m.get("name", "")) for m in (p.members or [])],
                is_me=p.id == me_id,
                paid=paid[p.id].quantize(CENT),
                share=share[p.id].quantize(CENT),
                net=nets[p.id],
            )
            for p in data.participants
        ],
        expenses=[
            ExpenseOut(
                id=e.id,
                description=e.description,
                amount=e.amount,
                date=e.date,
                paid_by=e.paid_by,
                paid_by_name=pname(e.paid_by),
                among=list(expense_shares[e.id]),
                split_all=not e.among,
                transaction_id=e.transaction_id,
                shares=expense_shares[e.id],
                created_by_name=names.get(e.created_by),
                can_delete=data.group.status == "open"
                and (owner or e.created_by == user.id or (me_id is not None and e.paid_by == me_id)),
            )
            for e in data.expenses
        ],
        payments=[
            PaymentOut(
                id=pay.id,
                from_participant=pay.from_participant,
                from_name=pname(pay.from_participant),
                to_participant=pay.to_participant,
                to_name=pname(pay.to_participant),
                amount=pay.amount,
                date=pay.date,
                can_delete=data.group.status == "open"
                and (owner or pay.created_by == user.id or me_id in (pay.from_participant, pay.to_participant)),
            )
            for pay in data.payments
        ],
        settlements=[
            SettlementOut(from_participant=a, from_name=pname(a), to_participant=b, to_name=pname(b), amount=v)
            for a, b, v in settle(nets)
        ],
    )


async def list_splits(session: AsyncSession, user: User) -> list[SplitSummary]:
    mine = await _my_workspaces(session, user.id)
    group_ids = set(
        await session.scalars(
            select(SplitParticipant.split_group_id).where(
                or_(SplitParticipant.user_id == user.id, SplitParticipant.household_workspace_id.in_(mine))
            )
        )
    )
    group_ids |= set(await session.scalars(select(SplitGroup.id).where(SplitGroup.workspace_id.in_(mine))))
    out = []
    for gid in group_ids:
        data = await _load(session, user, gid)
        _, _, nets, _ = _compute(data)
        workspace = await session.get(Workspace, data.group.workspace_id)
        out.append(SplitSummary(**_summary_fields(data, workspace.name if workspace else "", nets)))
    out.sort(key=lambda s: (s.status != "open", -s.updated_at.timestamp()))
    return out


# ------------------------------------------------------------- criar / editar


async def create(session: AsyncSession, user: User, workspace: Workspace, data: SplitIn) -> SplitGroup:
    group = SplitGroup(workspace_id=workspace.id, created_by=user.id, name=data.name, status="open")
    session.add(group)
    await session.flush()
    if workspace.type == "group":
        members, weight = await _people(session, user, workspace, HouseholdIn(member_ids=data.member_ids))
        participant = SplitParticipant(
            split_group_id=group.id, user_id=user.id, display_name=f"{workspace.name} ({user.name.split(' ')[0]})",
            weight=weight, household_workspace_id=workspace.id, members=members,
        )
    else:
        participant = SplitParticipant(
            split_group_id=group.id, user_id=user.id, display_name=user.name, weight=1,
            members=[{"user_id": str(user.id), "name": user.name}],
        )
    session.add(participant)
    await session.flush()
    return group


async def update(session: AsyncSession, user: User, split_id: uuid.UUID, data: SplitUpdate) -> None:
    loaded = await _load(session, user, split_id)
    if not _is_owner(loaded, user):
        raise Forbidden("Só quem criou a divisão pode renomear ou encerrar.")
    if data.name is not None:
        loaded.group.name = data.name
    if data.status is not None:
        loaded.group.status = data.status
    loaded.group.updated_at = _now()
    await session.flush()


async def delete(session: AsyncSession, user: User, split_id: uuid.UUID) -> None:
    loaded = await _load(session, user, split_id)
    if not _is_owner(loaded, user):
        raise Forbidden("Só quem criou a divisão pode excluí-la.")
    await session.delete(loaded.group)
    await session.flush()


async def update_household(
    session: AsyncSession, user: User, split_id: uuid.UUID, participant_id: uuid.UUID, data: HouseholdIn
) -> None:
    loaded = await _load(session, user, split_id)
    _require_open(loaded)
    part = next((p for p in loaded.participants if p.id == participant_id), None)
    if part is None:
        raise NotFound("Parte não encontrada.")
    if part.user_id != user.id:
        raise Forbidden("Só quem responde por essa parte pode mudar quem participa.")
    workspace = (
        await session.get(Workspace, part.household_workspace_id) if part.household_workspace_id else None
    )
    part.members, part.weight = await _people(session, user, workspace, data)
    loaded.group.updated_at = _now()
    await session.flush()


async def remove_participant(session: AsyncSession, user: User, split_id: uuid.UUID, participant_id: uuid.UUID) -> None:
    loaded = await _load(session, user, split_id)
    part = next((p for p in loaded.participants if p.id == participant_id), None)
    if part is None:
        raise NotFound("Parte não encontrada.")
    leaving = part.user_id == user.id
    if not (_is_owner(loaded, user) or leaving):
        raise Forbidden("Só quem criou a divisão pode remover alguém.")
    if part.user_id == loaded.group.created_by:
        raise InvalidInput("Quem criou a divisão não pode sair dela (exclua a divisão, se quiser).")
    used = any(e.paid_by == part.id or str(part.id) in map(str, e.among) for e in loaded.expenses) or any(
        part.id in (pay.from_participant, pay.to_participant) for pay in loaded.payments
    )
    if used:
        raise InvalidInput("Essa parte já tem despesas ou pagamentos. Exclua-os antes de remover.")
    await session.delete(part)
    await session.flush()


# ------------------------------------------------------------ despesas e acertos


def _validate_expense(loaded: Loaded, me: SplitParticipant | None, data: ExpenseIn) -> tuple[uuid.UUID, list[str]]:
    ids = [p.id for p in loaded.participants]
    paid_by = data.paid_by or (me.id if me else None)
    if paid_by not in ids:
        raise InvalidInput("Quem pagou precisa fazer parte da divisão.")
    if data.among is None:
        return paid_by, []
    among = list(dict.fromkeys(data.among))
    if not among or any(pid not in ids for pid in among):
        raise InvalidInput("Escolha entre quem a despesa é dividida.")
    if set(among) == set(ids):
        return paid_by, []  # todos: quem entrar depois também divide
    return paid_by, [str(x) for x in among]


async def add_expense(session: AsyncSession, user: User, split_id: uuid.UUID, data: ExpenseIn) -> None:
    loaded = await _load(session, user, split_id)
    _require_open(loaded)
    me = _require_participant(loaded)
    paid_by, among = _validate_expense(loaded, me, data)
    transaction_id = await _linked_transaction(session, user, loaded, data.transaction_id)
    session.add(
        SplitExpense(
            split_group_id=split_id, paid_by=paid_by, description=data.description, amount=data.amount,
            date=data.date or dt.date.today(), among=among, created_by=user.id, transaction_id=transaction_id,
        )
    )
    loaded.group.updated_at = _now()
    await session.flush()
    value = f"{data.amount:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    await _notify_others(session, loaded, user, f"{user.name.split(' ')[0]} lançou {data.description} (R$ {value})")


async def _notify_others(session: AsyncSession, loaded: Loaded, user: User, body: str) -> None:
    """Avisa no celular quem participa da divisão (menos quem lançou). Nunca falha a ação."""
    from app.modules.push import service as push

    ids: set[uuid.UUID] = set()
    for p in loaded.participants:
        if p.user_id:
            ids.add(p.user_id)
        ids |= {uuid.UUID(m["user_id"]) for m in (p.members or []) if m.get("user_id")}
    ids.discard(user.id)
    for uid in ids:
        await push.notify(session, uid, loaded.group.name, body, f"/divisoes/{loaded.group.id}",
                          tag=f"split:{loaded.group.id}")


async def _linked_transaction(session: AsyncSession, user: User, loaded: Loaded, transaction_id: uuid.UUID | None):
    """Despesa vinda do extrato: precisa ser de um espaço da pessoa e não pode entrar duas vezes."""
    if transaction_id is None:
        return None
    from app.modules.transactions.models import Transaction

    from app.modules.accounts.visibility import is_visible

    t = await session.get(Transaction, transaction_id)
    if t is None or t.deleted_at is not None:
        raise NotFound("Lançamento não encontrado.")
    # Vale lançamento de qualquer conta que a pessoa enxerga (inclui contas compartilhadas com um grupo dela).
    if t.workspace_id not in loaded.my_workspaces and not any(
            [await is_visible(session, ws, t.account_id) for ws in loaded.my_workspaces]):
        raise NotFound("Lançamento não encontrado.")
    if any(e.transaction_id == transaction_id for e in loaded.expenses):
        raise Conflict("Esse lançamento já está nesta divisão.")
    return t.id


def _can_change_expense(loaded: Loaded, user: User, expense: SplitExpense) -> bool:
    me_id = loaded.me.id if loaded.me else None
    return _is_owner(loaded, user) or expense.created_by == user.id or expense.paid_by == me_id


async def update_expense(
    session: AsyncSession, user: User, split_id: uuid.UUID, expense_id: uuid.UUID, data: ExpenseIn
) -> None:
    loaded = await _load(session, user, split_id)
    _require_open(loaded)
    expense = next((e for e in loaded.expenses if e.id == expense_id), None)
    if expense is None:
        raise NotFound("Despesa não encontrada.")
    if not _can_change_expense(loaded, user, expense):
        raise Forbidden("Só quem lançou, quem pagou ou quem criou a divisão pode editar.")
    paid_by, among = _validate_expense(loaded, loaded.me, data.model_copy(update={"paid_by": data.paid_by or expense.paid_by}))
    expense.paid_by, expense.among = paid_by, among
    expense.description, expense.amount = data.description, data.amount
    expense.date = data.date or expense.date
    expense.updated_at = loaded.group.updated_at = _now()
    await session.flush()


async def delete_expense(session: AsyncSession, user: User, split_id: uuid.UUID, expense_id: uuid.UUID) -> None:
    loaded = await _load(session, user, split_id)
    _require_open(loaded)
    expense = next((e for e in loaded.expenses if e.id == expense_id), None)
    if expense is None:
        raise NotFound("Despesa não encontrada.")
    if not _can_change_expense(loaded, user, expense):
        raise Forbidden("Só quem lançou, quem pagou ou quem criou a divisão pode excluir.")
    await session.delete(expense)
    loaded.group.updated_at = _now()
    await session.flush()


async def add_payment(session: AsyncSession, user: User, split_id: uuid.UUID, data: PaymentIn) -> None:
    loaded = await _load(session, user, split_id)
    _require_open(loaded)
    _require_participant(loaded)
    ids = {p.id for p in loaded.participants}
    if data.from_participant not in ids or data.to_participant not in ids:
        raise InvalidInput("As duas partes precisam fazer parte da divisão.")
    if data.from_participant == data.to_participant:
        raise InvalidInput("Escolha duas partes diferentes.")
    session.add(
        SplitPayment(
            split_group_id=split_id, from_participant=data.from_participant, to_participant=data.to_participant,
            amount=data.amount, date=data.date or dt.date.today(), created_by=user.id,
        )
    )
    loaded.group.updated_at = _now()
    await session.flush()


async def delete_payment(session: AsyncSession, user: User, split_id: uuid.UUID, payment_id: uuid.UUID) -> None:
    loaded = await _load(session, user, split_id)
    _require_open(loaded)
    pay = next((p for p in loaded.payments if p.id == payment_id), None)
    if pay is None:
        raise NotFound("Pagamento não encontrado.")
    me_id = loaded.me.id if loaded.me else None
    if not (_is_owner(loaded, user) or pay.created_by == user.id or me_id in (pay.from_participant, pay.to_participant)):
        raise Forbidden("Só as partes envolvidas podem excluir este pagamento.")
    await session.delete(pay)
    loaded.group.updated_at = _now()
    await session.flush()


# ------------------------------------------------------------------- convites


async def create_invite(session: AsyncSession, user: User, split_id: uuid.UUID) -> tuple[SplitInvite, str]:
    loaded = await _load(session, user, split_id)
    _require_open(loaded)
    _require_participant(loaded)
    raw = new_refresh_token()
    invite = SplitInvite(
        split_group_id=split_id, token_hash=hash_token(raw), invited_by=user.id, expires_at=_now() + INVITE_TTL
    )
    session.add(invite)
    await session.flush()
    return invite, raw


async def _find_invite(session: AsyncSession, raw: str) -> tuple[SplitInvite, SplitGroup]:
    invite = await session.scalar(select(SplitInvite).where(SplitInvite.token_hash == hash_token(raw)))
    group = await session.get(SplitGroup, invite.split_group_id) if invite else None
    if invite is None or group is None:
        raise NotFound("Convite não encontrado.")
    return invite, group


def _invite_status(invite: SplitInvite, group: SplitGroup) -> str:
    if invite.revoked_at:
        return "revoked"
    if invite.expires_at <= _now():
        return "expired"
    if group.status != "open":
        return "closed"
    return "valid"


async def invite_public(session: AsyncSession, raw: str) -> InvitePublicOut:
    invite, group = await _find_invite(session, raw)
    inviter = await session.get(User, invite.invited_by) if invite.invited_by else None
    people = sum(
        await session.scalars(select(SplitParticipant.weight).where(SplitParticipant.split_group_id == group.id))
    )
    return InvitePublicOut(
        split_name=group.name, invited_by=inviter.name if inviter else None, people=people,
        status=_invite_status(invite, group),
    )


async def join_options(session: AsyncSession, user: User) -> list[JoinOptionOut]:
    workspaces = await session.scalars(
        select(Workspace)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == user.id, Workspace.type == "group")
        .order_by(Workspace.name)
    )
    out = []
    for w in workspaces:
        out.append(
            JoinOptionOut(
                workspace_id=w.id, name=w.name,
                members=[MemberOut(user_id=u.id, name=u.name) for u in await _members(session, w.id)],
            )
        )
    return out


async def accept_invite(session: AsyncSession, user: User, raw: str, data: HouseholdIn) -> SplitGroup:
    invite, group = await _find_invite(session, raw)
    status = _invite_status(invite, group)
    if status != "valid":
        raise Conflict(
            {"expired": "Este convite expirou.", "revoked": "Este convite foi cancelado.",
             "closed": "Esta divisão já foi encerrada."}[status]
        )
    participants = list(
        await session.scalars(select(SplitParticipant).where(SplitParticipant.split_group_id == group.id))
    )
    mine = await _my_workspaces(session, user.id)
    if any(p.user_id == user.id for p in participants):
        raise Conflict("Você já participa desta divisão.")
    covered = next((p for p in participants if p.household_workspace_id in mine), None)
    if covered is not None and data.workspace_id is None:
        raise Conflict(f"Você já participa desta divisão pela família ({covered.display_name}).")

    if data.workspace_id is not None:
        workspace = await session.get(Workspace, data.workspace_id)
        if workspace is None or workspace.type != "group" or workspace.id not in mine:
            raise InvalidInput("Escolha um grupo do Porquinho do qual você faz parte.")
        if any(p.household_workspace_id == workspace.id for p in participants):
            raise Conflict("Essa família já participa desta divisão.")
        members, weight = await _people(session, user, workspace, data)
        part = SplitParticipant(
            split_group_id=group.id, user_id=user.id, display_name=f"{workspace.name} ({user.name.split(' ')[0]})",
            weight=weight, household_workspace_id=workspace.id, members=members,
        )
    else:
        members, weight = await _people(session, user, None, data)
        part = SplitParticipant(
            split_group_id=group.id, user_id=user.id, display_name=user.name, weight=weight, members=members,
        )
    session.add(part)
    group.updated_at = _now()
    await session.flush()
    return group
