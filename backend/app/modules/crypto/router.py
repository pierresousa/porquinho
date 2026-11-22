import hmac
import uuid
from typing import Annotated

from fastapi import APIRouter, Header, Response, status

from app.core.config import get_settings
from app.core.deps import CurrentWorkspace, DbSession
from app.modules.crypto import service
from app.modules.crypto.schemas import ChainOut, PortfolioOut, SyncOut, WalletIn, WalletUpdate
from app.shared.errors import Forbidden

router = APIRouter(prefix="/crypto", tags=["crypto"])


@router.get("/chains", response_model=list[ChainOut])
async def chains(ctx: CurrentWorkspace) -> list[ChainOut]:
    return service.list_chains()


@router.get("/portfolio", response_model=PortfolioOut, summary="Posições, preço médio e carteiras")
async def portfolio(ctx: CurrentWorkspace, session: DbSession) -> PortfolioOut:
    return await service.portfolio(session, ctx.workspace.id)


@router.post("/wallets", response_model=SyncOut, status_code=status.HTTP_201_CREATED,
             summary="Cadastra um endereço público e já sincroniza")
async def add_wallet(payload: WalletIn, ctx: CurrentWorkspace, session: DbSession) -> SyncOut:
    wallet = await service.create_wallet(session, ctx.workspace.id, ctx.user.id, payload)
    await session.commit()
    result = await service.sync_wallet(session, wallet)
    await session.commit()
    return result


@router.post("/wallets/{wallet_id}/sync", response_model=SyncOut)
async def sync(wallet_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession, full: bool = False) -> SyncOut:
    wallet = await service.get_wallet(session, ctx.workspace.id, wallet_id)
    if full:
        wallet.sync_cursor = None
    result = await service.sync_wallet(session, wallet)
    await session.commit()
    return result


@router.patch("/wallets/{wallet_id}", status_code=status.HTTP_204_NO_CONTENT)
async def rename(wallet_id: uuid.UUID, payload: WalletUpdate, ctx: CurrentWorkspace, session: DbSession) -> Response:
    wallet = await service.get_wallet(session, ctx.workspace.id, wallet_id)
    wallet.label = payload.label or None
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/wallets/{wallet_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete(wallet_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession) -> Response:
    wallet = await service.get_wallet(session, ctx.workspace.id, wallet_id)
    await service.delete_wallet(session, wallet)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


internal_router = APIRouter(prefix="/internal", tags=["infra"], include_in_schema=False)


@internal_router.post("/crypto/sync-all")
async def sync_all(session: DbSession, x_cron_secret: Annotated[str | None, Header()] = None) -> dict[str, int]:
    """Chamado pelo GitHub Actions (cron) para atualizar todas as carteiras."""
    secret = get_settings().cron_secret
    if not secret or not x_cron_secret or not hmac.compare_digest(secret, x_cron_secret):
        raise Forbidden("Acesso negado.")
    return {"wallets": await service.sync_workspace(session)}
