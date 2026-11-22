import uuid

from fastapi import APIRouter, Response, status

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.salary import service
from app.modules.salary.models import SalaryPromise
from app.modules.salary.schemas import PromiseIn, PromiseOut, PromiseUpdate, SimulationIn, SimulationOut
from app.modules.transactions.schemas import CategoryRef

router = APIRouter(tags=["salary"])


def _out(promise: SalaryPromise, category) -> PromiseOut:
    return PromiseOut(
        id=promise.id,
        description=promise.description,
        amount=promise.amount,
        day_of_month=promise.day_of_month,
        category=(
            CategoryRef(id=category.id, name=category.name, icon=category.icon, color=category.color)
            if category
            else None
        ),
        start_month=promise.start_month,
        end_month=promise.end_month,
        is_active=promise.is_active,
    )


@router.get("/salary-promises", response_model=list[PromiseOut])
async def list_promises(ctx: CurrentWorkspace, session: DbSession) -> list[PromiseOut]:
    return [_out(p, c) for p, c in await service.list_promises(session, ctx.workspace.id)]


@router.post("/salary-promises", response_model=PromiseOut, status_code=status.HTTP_201_CREATED)
async def create_promise(payload: PromiseIn, ctx: CurrentWorkspace, session: DbSession) -> PromiseOut:
    promise, category = await service.create_promise(session, ctx, payload)
    out = _out(promise, category)
    await session.commit()
    return out


@router.patch("/salary-promises/{promise_id}", response_model=PromiseOut)
async def update_promise(
    promise_id: uuid.UUID, payload: PromiseUpdate, ctx: CurrentWorkspace, session: DbSession
) -> PromiseOut:
    promise = await service.get_promise(session, ctx.workspace.id, promise_id)
    promise, category = await service.update_promise(session, ctx.workspace.id, promise, payload)
    out = _out(promise, category)
    await session.commit()
    return out


@router.delete("/salary-promises/{promise_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_promise(promise_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession) -> Response:
    promise = await service.get_promise(session, ctx.workspace.id, promise_id)
    await service.delete_promise(session, promise)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/simulator", response_model=SimulationOut, summary="Simula o impacto de uma compra (não grava nada)")
async def simulate(payload: SimulationIn, ctx: CurrentWorkspace, session: DbSession) -> SimulationOut:
    return await service.simulate(session, ctx, payload)
