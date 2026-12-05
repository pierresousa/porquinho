import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.investments import flows, service
from app.modules.investments.schemas import (
    Candidate,
    ConvertIn,
    ConvertOut,
    FlowCandidate,
    FlowsOut,
    LinkIn,
    MovementIn,
    ReserveOut,
    ReserveSettingsIn,
    SetBalanceIn,
)

router = APIRouter(prefix="/investments", tags=["investments"])


@router.get("/reserve", response_model=ReserveOut, summary="Reserva de emergência: saldo, meta e progresso")
async def get_reserve(ctx: CurrentWorkspace, session: DbSession) -> ReserveOut:
    result = await service.summary(session, ctx.workspace.id, viewer_id=ctx.user.id)
    await session.commit()  # cria a configuração padrão na primeira visita
    return result


@router.put("/reserve", response_model=ReserveOut)
async def update_reserve(payload: ReserveSettingsIn, ctx: CurrentWorkspace, session: DbSession) -> ReserveOut:
    await service.update_settings(session, ctx.workspace.id, payload)
    result = await service.summary(session, ctx.workspace.id, viewer_id=ctx.user.id)
    await session.commit()
    return result


@router.post("/reserve/movements", response_model=ReserveOut, status_code=status.HTTP_201_CREATED)
async def add_movement(payload: MovementIn, ctx: CurrentWorkspace, session: DbSession) -> ReserveOut:
    await service.add_movement(session, ctx, payload)
    result = await service.summary(session, ctx.workspace.id, viewer_id=ctx.user.id)
    await session.commit()
    return result


@router.delete("/reserve/movements/{movement_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_movement(movement_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession) -> Response:
    await service.delete_movement(session, ctx, movement_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/reserve/balance", response_model=ReserveOut, summary="Informa o saldo atual (a diferença vira rendimento)")
async def set_balance(payload: SetBalanceIn, ctx: CurrentWorkspace, session: DbSession) -> ReserveOut:
    await service.set_balance(session, ctx, payload)
    result = await service.summary(session, ctx.workspace.id, viewer_id=ctx.user.id)
    await session.commit()
    return result


@router.get("/reserve/candidates", response_model=list[Candidate],
            summary="Lançamentos recentes que podem ser aportes ou resgates")
async def candidates(ctx: CurrentWorkspace, session: DbSession) -> list[Candidate]:
    return await service.candidates(session, ctx.workspace.id)


@router.post("/reserve/link", response_model=ReserveOut, status_code=status.HTTP_201_CREATED,
             summary="Usa um lançamento do extrato como aporte/resgate")
async def link(payload: LinkIn, ctx: CurrentWorkspace, session: DbSession) -> ReserveOut:
    await service.link_transaction(session, ctx, payload)
    result = await service.summary(session, ctx.workspace.id, viewer_id=ctx.user.id)
    await session.commit()
    return result


@router.get("/flows", response_model=FlowsOut, summary="Aplicações e resgates por mês (lançamentos de investimento)")
async def investment_flows(ctx: CurrentWorkspace, session: DbSession,
                           months: Annotated[int, Query(ge=1, le=60)] = 12) -> FlowsOut:
    return await flows.flows(session, ctx.workspace.id, months)


@router.get("/flows/candidates", response_model=list[FlowCandidate],
            summary="Lançamentos antigos que parecem aplicação/resgate (para converter)")
async def flow_candidates(ctx: CurrentWorkspace, session: DbSession) -> list[FlowCandidate]:
    return await flows.candidates(session, ctx.workspace.id)


@router.post("/flows/convert", response_model=ConvertOut,
             summary="Converter lançamentos escolhidos para Investimento")
async def convert_flows(payload: ConvertIn, ctx: CurrentWorkspace, session: DbSession) -> ConvertOut:
    count = await flows.convert(session, ctx.workspace.id, payload.ids)
    await session.commit()
    return ConvertOut(converted=count)
