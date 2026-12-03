import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.accounts.models import FinancialAccount
from app.modules.accounts.schemas import AccountIn, AccountOut, AccountUpdate, OwnerRef
from app.modules.auth.models import User
from app.modules.workspaces.models import WorkspaceMember
from app.shared.errors import InvalidInput, NotFound


async def _check_owner(session: AsyncSession, workspace_id: uuid.UUID, owner_id: uuid.UUID) -> None:
    member = await session.scalar(
        select(WorkspaceMember.user_id).where(WorkspaceMember.workspace_id == workspace_id,
                                              WorkspaceMember.user_id == owner_id)
    )
    if member is None:
        raise InvalidInput("O titular precisa fazer parte deste espaço.")


async def to_out(session: AsyncSession, accounts: list[FinancialAccount]) -> list[AccountOut]:
    ids = {a.owner_id for a in accounts if a.owner_id}
    names = {u.id: u.name for u in await session.scalars(select(User).where(User.id.in_(ids)))} if ids else {}
    return [
        AccountOut(id=a.id, name=a.name, type=a.type, institution=a.institution, archived_at=a.archived_at,
                   card_limit=a.card_limit, card_due_day=a.card_due_day,
                   owner=OwnerRef(id=a.owner_id, name=names[a.owner_id]) if a.owner_id in names else None)
        for a in accounts
    ]


async def list_accounts(
    session: AsyncSession, workspace_id: uuid.UUID, include_archived: bool = False
) -> list[FinancialAccount]:
    # A conta virtual "Caixinhas" é do sistema: não aparece na lista de contas.
    stmt = select(FinancialAccount).where(FinancialAccount.workspace_id == workspace_id,
                                          FinancialAccount.type != "envelope")
    if not include_archived:
        stmt = stmt.where(FinancialAccount.archived_at.is_(None))
    result = await session.scalars(stmt.order_by(FinancialAccount.created_at))
    return list(result)


async def get_account(
    session: AsyncSession, workspace_id: uuid.UUID, account_id: uuid.UUID
) -> FinancialAccount:
    account = await session.scalar(
        select(FinancialAccount).where(
            FinancialAccount.id == account_id, FinancialAccount.workspace_id == workspace_id
        )
    )
    if account is None:
        raise NotFound("Conta não encontrada.")
    return account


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
