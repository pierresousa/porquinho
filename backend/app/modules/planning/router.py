import uuid
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.planning import service
from app.modules.planning.schemas import BillIn, BillOut, BillUpdate, ProjectionOut
from app.modules.transactions.schemas import CategoryRef

router = APIRouter(tags=["planning"])


def _out(bill, category) -> BillOut:
    return BillOut(
        id=bill.id,
        description=bill.description,
        amount=bill.amount,
        day_of_month=bill.day_of_month,
        category=(
            CategoryRef(id=category.id, name=category.name, icon=category.icon, color=category.color)
            if category
            else None
        ),
        start_month=bill.start_month,
        end_month=bill.end_month,
        is_active=bill.is_active,
    )


@router.get("/bills", response_model=list[BillOut])
async def list_bills(ctx: CurrentWorkspace, session: DbSession) -> list[BillOut]:
    return [_out(b, c) for b, c in await service.list_bills(session, ctx.workspace.id)]


@router.post("/bills", response_model=BillOut, status_code=201)
async def create_bill(data: BillIn, ctx: CurrentWorkspace, session: DbSession) -> BillOut:
    bill, category = await service.create_bill(session, ctx, data)
    out = _out(bill, category)
    await session.commit()
    return out


@router.patch("/bills/{bill_id}", response_model=BillOut)
async def update_bill(bill_id: uuid.UUID, data: BillUpdate, ctx: CurrentWorkspace, session: DbSession) -> BillOut:
    bill = await service.get_bill(session, ctx.workspace.id, bill_id)
    bill, category = await service.update_bill(session, ctx.workspace.id, bill, data)
    out = _out(bill, category)
    await session.commit()
    return out


@router.delete("/bills/{bill_id}", status_code=204)
async def delete_bill(bill_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession) -> Response:
    await service.delete_bill(session, await service.get_bill(session, ctx.workspace.id, bill_id))
    await session.commit()
    return Response(status_code=204)


@router.get("/projection", response_model=ProjectionOut, summary="Projeção de ganhos e gastos dos próximos meses")
async def projection(
    ctx: CurrentWorkspace,
    session: DbSession,
    months: Annotated[int, Query(ge=3, le=36)] = 12,
    variable: Annotated[Decimal | None, Query(ge=0, le=10_000_000)] = None,
) -> ProjectionOut:
    return await service.projection(session, ctx, months, variable)
