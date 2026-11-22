import uuid

from fastapi import APIRouter, Response, status

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.crypto import service
from app.modules.crypto.schemas import ChainOut, PortfolioOut, SyncOut, WalletIn, WalletUpdate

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


@router.post(
    "/sync-stale",
    summary="Atualiza as carteiras do espaço lidas há mais de 1 hora (chamado ao abrir a aba Cripto)",
)
async def sync_stale(ctx: CurrentWorkspace, session: DbSession) -> dict[str, int]:
    return {"synced": await service.sync_stale(session, ctx.workspace.id)}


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
