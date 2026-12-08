import uuid
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.planning import recurring, service
from app.modules.planning.schemas import BillIn, BillOut, BillSuggestion, BillUpdate, DismissIn, ProjectionOut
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


@router.get("/bills/suggestions", response_model=list[BillSuggestion], summary="Contas fixas achadas nos extratos")
async def bill_suggestions(ctx: CurrentWorkspace, session: DbSession) -> list[BillSuggestion]:
    out = []
    for s in await recurring.suggestions(session, ctx.workspace.id):
        cat = s.pop("category")
        out.append(BillSuggestion(
            **s, category=CategoryRef(id=cat.id, name=cat.name, icon=cat.icon, color=cat.color) if cat else None,
        ))
    return out


@router.post("/bills/suggestions/dismiss", status_code=204, summary="Não é conta fixa: não sugerir de novo")
async def dismiss_suggestion(payload: DismissIn, ctx: CurrentWorkspace, session: DbSession) -> Response:
    await recurring.dismiss(session, ctx.workspace.id, payload.key)
    await session.commit()
    return Response(status_code=204)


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
    months: Annotated[int, Query(ge=1, le=60)] = 12,  # até 5 anos; a tela deixa escolher o mês final
    variable: Annotated[Decimal | None, Query(ge=0, le=10_000_000)] = None,
) -> ProjectionOut:
    return await service.projection(session, ctx, months, variable)


class RatesOut(BaseModel):
    selic: Decimal  # meta Selic, % a.a.
    cdi: Decimal  # CDI ≈ Selic − 0,10
    source: str  # bcb | fallback


@router.get("/rates", response_model=RatesOut, summary="Selic e CDI de agora (Banco Central)")
async def rates(ctx: CurrentWorkspace) -> RatesOut:
    from app.modules.financing.payoff import current_selic

    selic, source = await current_selic()
    return RatesOut(selic=selic, cdi=max(Decimal("0"), selic - Decimal("0.10")), source=source)
