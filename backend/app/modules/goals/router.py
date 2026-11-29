import uuid

from fastapi import APIRouter, Response, status

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.goals import service
from app.modules.goals.schemas import DepositIn, GoalIn, GoalsOut, GoalUpdate

router = APIRouter(prefix="/goals", tags=["goals"])


@router.get("", response_model=GoalsOut, summary="Objetivos, quanto guardar por mês e se cabe")
async def overview(ctx: CurrentWorkspace, session: DbSession) -> GoalsOut:
    return await service.overview(session, ctx)


@router.post("", response_model=GoalsOut, status_code=status.HTTP_201_CREATED)
async def create(payload: GoalIn, ctx: CurrentWorkspace, session: DbSession) -> GoalsOut:
    await service.create(session, ctx, payload)
    await session.commit()
    return await service.overview(session, ctx)


@router.patch("/{goal_id}", response_model=GoalsOut)
async def update(goal_id: uuid.UUID, payload: GoalUpdate, ctx: CurrentWorkspace, session: DbSession) -> GoalsOut:
    await service.update(session, ctx.workspace.id, goal_id, payload)
    await session.commit()
    return await service.overview(session, ctx)


@router.post("/{goal_id}/deposit", response_model=GoalsOut, summary="Guardar (ou retirar) um valor")
async def deposit(goal_id: uuid.UUID, payload: DepositIn, ctx: CurrentWorkspace, session: DbSession) -> GoalsOut:
    await service.deposit(session, ctx.workspace.id, goal_id, payload.amount)
    await session.commit()
    return await service.overview(session, ctx)


@router.delete("/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete(goal_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession) -> Response:
    await service.delete(session, ctx.workspace.id, goal_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
