import uuid

from fastapi import APIRouter, Response, status

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.accounts import service
from app.modules.accounts.schemas import AccountIn, AccountOut, AccountUpdate

router = APIRouter(prefix="/accounts", tags=["accounts"])


@router.get("", response_model=list[AccountOut])
async def list_accounts(ctx: CurrentWorkspace, session: DbSession, include_archived: bool = False):
    return await service.to_out(session, await service.list_accounts(session, ctx.workspace.id, include_archived))


@router.post("", response_model=AccountOut, status_code=status.HTTP_201_CREATED)
async def create_account(payload: AccountIn, ctx: CurrentWorkspace, session: DbSession):
    account = await service.create_account(session, ctx.workspace.id, ctx.user.id, payload)
    await session.commit()
    return (await service.to_out(session, [account]))[0]


@router.patch("/{account_id}", response_model=AccountOut)
async def update_account(
    account_id: uuid.UUID, payload: AccountUpdate, ctx: CurrentWorkspace, session: DbSession
):
    account = await service.get_account(session, ctx.workspace.id, account_id)
    await service.update_account(session, account, payload)
    await session.commit()
    return (await service.to_out(session, [account]))[0]


@router.delete("/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
async def archive_account(account_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession):
    account = await service.get_account(session, ctx.workspace.id, account_id)
    await service.archive_account(session, account)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
