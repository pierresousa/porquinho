import datetime as dt
import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.transactions import service
from app.modules.transactions.schemas import (
    SplitIn,
    SplitOut,
    TagSummary,
    TransactionIn,
    TransactionKind,
    TransactionOut,
    TransactionPage,
    TransactionUpdate,
)

router = APIRouter(prefix="/transactions", tags=["transactions"])


@router.get("", response_model=TransactionPage)
async def list_transactions(
    ctx: CurrentWorkspace,
    session: DbSession,
    date_from: dt.date | None = None,
    date_to: dt.date | None = None,
    account_id: uuid.UUID | None = None,
    category_id: uuid.UUID | None = None,
    kind: TransactionKind | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    uncategorized: bool = False,
    tag: Annotated[str | None, Query(max_length=40)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TransactionPage:
    filters = service.TransactionFilters(
        date_from=date_from,
        date_to=date_to,
        account_id=account_id,
        category_id=category_id,
        kind=kind,
        q=q,
        uncategorized=uncategorized,
        tag=tag,
    )
    items, total, totals = await service.list_transactions(
        session, ctx.workspace.id, filters, limit, offset
    )
    return TransactionPage(items=[service.to_out(t) for t in items], total=total, totals=totals)


@router.get("/tags", response_model=list[TagSummary], summary="Etiquetas usadas, com o total de cada uma")
async def tags(ctx: CurrentWorkspace, session: DbSession) -> list[TagSummary]:
    return await service.tag_summary(session, ctx.workspace.id)


@router.get("/{transaction_id}/split", response_model=SplitOut, summary="Partes de um lançamento dividido")
async def get_split(transaction_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession) -> SplitOut:
    t = await service.get_transaction(session, ctx.workspace.id, transaction_id)
    return await service.get_split(session, ctx.workspace.id, t)


@router.put("/{transaction_id}/split", response_model=SplitOut,
            summary="Dividir um lançamento em categorias (uma parte só desfaz a divisão)")
async def split(transaction_id: uuid.UUID, payload: SplitIn, ctx: CurrentWorkspace, session: DbSession) -> SplitOut:
    t = await service.get_transaction(session, ctx.workspace.id, transaction_id)
    result = await service.split_transaction(session, ctx.workspace.id, t, payload, ctx.user.id)
    await session.commit()
    return result


@router.post("", response_model=TransactionOut, status_code=status.HTTP_201_CREATED)
async def create_transaction(
    payload: TransactionIn, ctx: CurrentWorkspace, session: DbSession
) -> TransactionOut:
    transaction = await service.create_transaction(session, ctx.workspace.id, ctx.user.id, payload)
    out = service.to_out(transaction)
    await session.commit()
    return out


@router.get("/{transaction_id}", response_model=TransactionOut)
async def get_transaction(
    transaction_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession
) -> TransactionOut:
    return service.to_out(await service.get_transaction(session, ctx.workspace.id, transaction_id))


@router.patch("/{transaction_id}", response_model=TransactionOut)
async def update_transaction(
    transaction_id: uuid.UUID, payload: TransactionUpdate, ctx: CurrentWorkspace, session: DbSession
) -> TransactionOut:
    transaction = await service.get_transaction(session, ctx.workspace.id, transaction_id)
    updated = await service.update_transaction(
        session, ctx.workspace.id, transaction, payload, user_id=ctx.user.id
    )
    out = service.to_out(updated)
    await session.commit()
    return out


@router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transaction(transaction_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession):
    transaction = await service.get_transaction(session, ctx.workspace.id, transaction_id)
    await service.delete_transaction(session, transaction)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
