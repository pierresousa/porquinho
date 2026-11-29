import datetime as dt
import uuid

from fastapi import APIRouter, Response, status

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.insights import service
from app.modules.insights.schemas import Anomaly, BudgetIn, BudgetsOut, MonthCloseOut

router = APIRouter(tags=["insights"])


@router.get("/budgets", response_model=BudgetsOut, summary="Orçamentos por categoria no mês")
async def list_budgets(ctx: CurrentWorkspace, session: DbSession, month: str | None = None) -> BudgetsOut:
    return await service.budgets(session, ctx.workspace.id, service.parse_month(month, dt.date.today()))


@router.put("/budgets/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def set_budget(category_id: uuid.UUID, payload: BudgetIn, ctx: CurrentWorkspace, session: DbSession) -> Response:
    await service.set_budget(session, ctx.workspace.id, category_id, payload.amount)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/budgets/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_budget(category_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession) -> Response:
    await service.delete_budget(session, ctx.workspace.id, category_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/insights/anomalies", response_model=list[Anomaly], summary="Gastos fora do padrão no mês")
async def anomalies(ctx: CurrentWorkspace, session: DbSession) -> list[Anomaly]:
    return await service.anomalies(session, ctx.workspace.id)


@router.get("/insights/month-close", response_model=MonthCloseOut, summary="Fechamento do mês (padrão: o anterior)")
async def month_close(ctx: CurrentWorkspace, session: DbSession, month: str | None = None) -> MonthCloseOut:
    default = service.add_months(service.first_of(dt.date.today()), -1)
    return await service.month_close(session, ctx.workspace, service.parse_month(month, default))
