import uuid

from fastapi import APIRouter, Response, status

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.stocks import service
from app.modules.stocks.schemas import IncomeIn, QuoteOut, StocksOverview, TradeIn, clean_ticker
from app.shared.errors import InvalidInput

router = APIRouter(prefix="/stocks", tags=["stocks"])


@router.get("", response_model=StocksOverview, summary="Carteira, proventos e IR mensal")
async def overview(ctx: CurrentWorkspace, session: DbSession, refresh: bool = False) -> StocksOverview:
    result = await service.overview(session, ctx.workspace.id, refresh=refresh)
    await session.commit()  # grava o cache de cotações
    return result


@router.get("/quote/{ticker}", response_model=QuoteOut, summary="Confere um código da B3")
async def quote(ticker: str, ctx: CurrentWorkspace, session: DbSession) -> QuoteOut:
    try:
        code = clean_ticker(ticker)
    except ValueError as exc:
        raise InvalidInput(str(exc)) from None
    result = await service.quote(session, code)
    await session.commit()
    return result


@router.post("/trades", status_code=status.HTTP_201_CREATED, response_model=StocksOverview)
async def add_trade(payload: TradeIn, ctx: CurrentWorkspace, session: DbSession) -> StocksOverview:
    await service.add_trade(session, ctx, payload)
    result = await service.overview(session, ctx.workspace.id)
    await session.commit()
    return result


@router.delete("/trades/{trade_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_trade(trade_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession) -> Response:
    await service.delete_trade(session, ctx.workspace.id, trade_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/incomes", status_code=status.HTTP_201_CREATED, response_model=StocksOverview)
async def add_income(payload: IncomeIn, ctx: CurrentWorkspace, session: DbSession) -> StocksOverview:
    await service.add_income(session, ctx, payload)
    result = await service.overview(session, ctx.workspace.id)
    await session.commit()
    return result


@router.delete("/incomes/{income_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_income(income_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession) -> Response:
    await service.delete_income(session, ctx.workspace.id, income_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
