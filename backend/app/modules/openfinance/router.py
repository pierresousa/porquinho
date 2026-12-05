import uuid

from fastapi import APIRouter, Query, Response, status

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.openfinance import service
from app.modules.openfinance.schemas import (
    AccountLinkIn,
    ConnectTokenOut,
    CredentialsIn,
    ItemIn,
    OpenFinanceOut,
    SecretExpiryIn,
    SyncOut,
)

router = APIRouter(prefix="/openfinance", tags=["openfinance"])


@router.get("", response_model=OpenFinanceOut, summary="Estado da conexão com o Meu Pluggy (sem a credencial)")
async def overview(ctx: CurrentWorkspace, session: DbSession) -> OpenFinanceOut:
    return await service.overview(session, ctx)


@router.put("/credentials", response_model=OpenFinanceOut,
            summary="Salvar Client ID e Secret (validados no Pluggy e guardados cifrados)")
async def save_credentials(payload: CredentialsIn, ctx: CurrentWorkspace, session: DbSession) -> OpenFinanceOut:
    await service.save_credentials(session, ctx, payload.client_id, payload.client_secret, payload.secret_expires_on)
    await session.commit()
    return await service.overview(session, ctx)


@router.put("/secret-expiry", response_model=OpenFinanceOut,
            summary="Informar até quando o Client Secret vale (como aparece no painel do Pluggy)")
async def secret_expiry(payload: SecretExpiryIn, ctx: CurrentWorkspace, session: DbSession) -> OpenFinanceOut:
    await service.set_secret_expiry(session, ctx, payload.secret_expires_on)
    await session.commit()
    return await service.overview(session, ctx)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT,
               summary="Desconectar: apaga a credencial e os vínculos (os lançamentos ficam)")
async def disconnect(ctx: CurrentWorkspace, session: DbSession) -> Response:
    await service.disconnect(session, ctx)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/connect-token", response_model=ConnectTokenOut, summary="Token do widget do Pluggy")
async def connect_token(ctx: CurrentWorkspace, session: DbSession,
                        item_id: str | None = Query(default=None, max_length=64, pattern=r"^[A-Za-z0-9-]+$")
                        ) -> ConnectTokenOut:
    return ConnectTokenOut(access_token=await service.connect_token(session, ctx, item_id))


@router.post("/items", response_model=OpenFinanceOut, summary="Adicionar uma conexão do Meu Pluggy")
async def add_item(payload: ItemIn, ctx: CurrentWorkspace, session: DbSession) -> OpenFinanceOut:
    await service.add_item(session, ctx, payload.item_id)
    await session.commit()
    return await service.overview(session, ctx)


@router.delete("/items/{item_id}", response_model=OpenFinanceOut, summary="Remover uma conexão")
async def remove_item(item_id: str, ctx: CurrentWorkspace, session: DbSession) -> OpenFinanceOut:
    await service.remove_item(session, ctx, item_id)
    await session.commit()
    return await service.overview(session, ctx)


@router.put("/accounts/{link_id}", response_model=OpenFinanceOut,
            summary="Escolher a conta do Porquinho que recebe uma conta do banco")
async def link_account(link_id: uuid.UUID, payload: AccountLinkIn, ctx: CurrentWorkspace,
                       session: DbSession) -> OpenFinanceOut:
    await service.link_account(session, ctx, link_id, payload)
    await session.commit()
    return await service.overview(session, ctx)


@router.post("/sync", response_model=SyncOut,
             summary="Sincronizar agora (auto=true: só se ainda não sincronizou hoje)")
async def sync(ctx: CurrentWorkspace, session: DbSession, auto: bool = False) -> SyncOut:
    result = await service.sync(session, ctx, auto)
    await session.commit()
    return result
