import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.accounts.models import FinancialAccount
from app.modules.accounts.schemas import AccountIn, AccountUpdate
from app.shared.errors import NotFound


async def list_accounts(
    session: AsyncSession, workspace_id: uuid.UUID, include_archived: bool = False
) -> list[FinancialAccount]:
    stmt = select(FinancialAccount).where(FinancialAccount.workspace_id == workspace_id)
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
    account = FinancialAccount(
        workspace_id=workspace_id,
        name=data.name,
        type=data.type,
        institution=data.institution,
        created_by=user_id,
    )
    session.add(account)
    await session.flush()
    return account


async def update_account(
    session: AsyncSession, account: FinancialAccount, data: AccountUpdate
) -> FinancialAccount:
    for field, value in data.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(account, field, value)
    await session.flush()
    return account


async def archive_account(session: AsyncSession, account: FinancialAccount) -> None:
    """Contas são arquivadas (não apagadas) para preservar o histórico."""
    account.archived_at = datetime.now(UTC)
    await session.flush()
