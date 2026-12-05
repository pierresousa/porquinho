import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.accounts.models import AccountShare, FinancialAccount
from app.modules.accounts.schemas import AccountIn, AccountOut, AccountUpdate, OwnerRef, WorkspaceRef
from app.modules.accounts.visibility import account_filter
from app.modules.auth.models import User
from app.modules.workspaces.models import Workspace, WorkspaceMember, WorkspaceType
from app.shared.errors import Forbidden, InvalidInput, NotFound


async def _check_owner(session: AsyncSession, workspace_id: uuid.UUID, owner_id: uuid.UUID) -> None:
    member = await session.scalar(
        select(WorkspaceMember.user_id).where(WorkspaceMember.workspace_id == workspace_id,
                                              WorkspaceMember.user_id == owner_id)
    )
    if member is None:
        raise InvalidInput("O titular precisa fazer parte deste espaço.")


def _ws_label(ws: Workspace) -> str:
    return "Pessoal" if ws.type == WorkspaceType.personal else ws.name


async def to_out(session: AsyncSession, accounts: list[FinancialAccount],
                 workspace_id: uuid.UUID | None = None) -> list[AccountOut]:
    """``workspace_id`` = espaço que está olhando: marca as contas que moram em outro lugar."""
    ids = {a.owner_id for a in accounts if a.owner_id}
    names = {u.id: u.name for u in await session.scalars(select(User).where(User.id.in_(ids)))} if ids else {}
    shares: dict[uuid.UUID, list[uuid.UUID]] = {}
    if accounts:
        for sh in await session.scalars(select(AccountShare).where(
                AccountShare.account_id.in_([a.id for a in accounts]))):
            shares.setdefault(sh.account_id, []).append(sh.workspace_id)
    ws_ids = {a.workspace_id for a in accounts} | {w for v in shares.values() for w in v}
    spaces = {w.id: w for w in await session.scalars(select(Workspace).where(Workspace.id.in_(ws_ids)))} \
        if ws_ids else {}
    out = []
    for a in accounts:
        home = spaces.get(a.workspace_id)
        elsewhere = workspace_id is not None and a.workspace_id != workspace_id and home is not None
        out.append(AccountOut(
            id=a.id, name=a.name, type=a.type, institution=a.institution, archived_at=a.archived_at,
            card_limit=a.card_limit, card_due_day=a.card_due_day,
            owner=OwnerRef(id=a.owner_id, name=names[a.owner_id]) if a.owner_id in names else None,
            home=WorkspaceRef(id=home.id, name=_ws_label(home)) if elsewhere and home else None,
            shared_in=[WorkspaceRef(id=w, name=_ws_label(spaces[w])) for w in shares.get(a.id, []) if w in spaces],
        ))
    return out


async def list_accounts(
    session: AsyncSession, workspace_id: uuid.UUID, include_archived: bool = False
) -> list[FinancialAccount]:
    # A conta virtual "Caixinhas" é do sistema: não aparece na lista de contas.
    # Inclui as contas que moram em outro espaço e aparecem aqui (ver accounts/visibility.py).
    stmt = select(FinancialAccount).where(account_filter(workspace_id), FinancialAccount.type != "envelope")
    if not include_archived:
        stmt = stmt.where(FinancialAccount.archived_at.is_(None))
    result = await session.scalars(stmt.order_by(FinancialAccount.created_at))
    return list(result)


async def get_account(
    session: AsyncSession, workspace_id: uuid.UUID, account_id: uuid.UUID, *, home_only: bool = False
) -> FinancialAccount:
    """Conta visível no espaço. ``home_only``: só se ela mora aqui (para mudar nome, titular etc.)."""
    account = await session.scalar(
        select(FinancialAccount).where(FinancialAccount.id == account_id, account_filter(workspace_id))
    )
    if account is None:
        raise NotFound("Conta não encontrada.")
    if home_only and account.workspace_id != workspace_id:
        home = await session.get(Workspace, account.workspace_id)
        where = _ws_label(home) if home else "no espaço dela"
        raise InvalidInput(f"Esta conta é do espaço {where}. Altere os dados dela por lá.")
    return account


async def set_shares(session: AsyncSession, account: FinancialAccount, user_id: uuid.UUID,
                     workspace_ids: list[uuid.UUID]) -> None:
    """Grupos onde a conta aparece além do espaço dela. Só o titular decide."""
    if account.owner_id != user_id:
        raise Forbidden("Só o titular da conta escolhe onde ela aparece.")
    if account.type == "envelope":
        raise InvalidInput("Esta conta não pode ser compartilhada.")
    wanted = set(workspace_ids) - {account.workspace_id}
    if wanted:
        allowed = set(await session.scalars(
            select(Workspace.id).join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id).where(
                WorkspaceMember.user_id == user_id, Workspace.type == WorkspaceType.group,
                Workspace.id.in_(wanted))))
        if allowed != wanted:
            raise InvalidInput("Escolha grupos dos quais você faz parte.")
    current = {sh.workspace_id: sh for sh in await session.scalars(
        select(AccountShare).where(AccountShare.account_id == account.id))}
    for ws_id, sh in current.items():
        if ws_id not in wanted:
            await session.delete(sh)
    for ws_id in wanted - set(current):
        session.add(AccountShare(account_id=account.id, workspace_id=ws_id))
    await session.flush()


async def drop_member_shares(session: AsyncSession, workspace_id: uuid.UUID, user_id: uuid.UUID) -> None:
    """Quem sai do grupo leva as próprias contas compartilhadas com ele."""
    mine = select(FinancialAccount.id).where(FinancialAccount.owner_id == user_id)
    for sh in await session.scalars(select(AccountShare).where(AccountShare.workspace_id == workspace_id,
                                                               AccountShare.account_id.in_(mine))):
        await session.delete(sh)
    await session.flush()


async def create_account(
    session: AsyncSession, workspace_id: uuid.UUID, user_id: uuid.UUID, data: AccountIn
) -> FinancialAccount:
    owner_id = data.owner_id or user_id
    if data.owner_id:
        await _check_owner(session, workspace_id, data.owner_id)
    account = FinancialAccount(
        workspace_id=workspace_id,
        name=data.name,
        type=data.type,
        institution=data.institution,
        created_by=user_id,
        owner_id=owner_id,
    )
    session.add(account)
    await session.flush()
    return account


async def update_account(
    session: AsyncSession, account: FinancialAccount, data: AccountUpdate
) -> FinancialAccount:
    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    if "owner_id" in changes:
        await _check_owner(session, account.workspace_id, changes["owner_id"])
    for field, value in changes.items():
        setattr(account, field, value)
    await session.flush()
    return account


async def archive_account(session: AsyncSession, account: FinancialAccount) -> None:
    """Contas são arquivadas (não apagadas) para preservar o histórico."""
    account.archived_at = datetime.now(UTC)
    await session.flush()
