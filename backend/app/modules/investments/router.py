import uuid

from fastapi import APIRouter, Response, status

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.investments import service
from app.modules.investments.schemas import MovementIn, ReserveOut, ReserveSettingsIn, StocksOut

router = APIRouter(prefix="/investments", tags=["investments"])


@router.get("/reserve", response_model=ReserveOut, summary="Reserva de emergência: saldo, meta e progresso")
async def get_reserve(ctx: CurrentWorkspace, session: DbSession) -> ReserveOut:
    result = await service.summary(session, ctx.workspace.id)
    await session.commit()  # cria a configuração padrão na primeira visita
    return result


@router.put("/reserve", response_model=ReserveOut)
async def update_reserve(payload: ReserveSettingsIn, ctx: CurrentWorkspace, session: DbSession) -> ReserveOut:
    await service.update_settings(session, ctx.workspace.id, payload)
    result = await service.summary(session, ctx.workspace.id)
    await session.commit()
    return result


@router.post("/reserve/movements", response_model=ReserveOut, status_code=status.HTTP_201_CREATED)
async def add_movement(payload: MovementIn, ctx: CurrentWorkspace, session: DbSession) -> ReserveOut:
    await service.add_movement(session, ctx, payload)
    result = await service.summary(session, ctx.workspace.id)
    await session.commit()
    return result


@router.delete("/reserve/movements/{movement_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_movement(movement_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession) -> Response:
    await service.delete_movement(session, ctx.workspace.id, movement_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/stocks", response_model=StocksOut, summary="Ações — provisionado (em breve)")
async def stocks(ctx: CurrentWorkspace) -> StocksOut:
    return StocksOut(message="O módulo de ações está em construção.")
