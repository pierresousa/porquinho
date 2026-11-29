import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Query

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.dashboard import service
from app.modules.dashboard.schemas import DashboardOut, MemberSpending
from app.shared.errors import InvalidInput

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardOut, summary="Resumo do período (padrão: mês atual)")
async def dashboard(
    ctx: CurrentWorkspace,
    session: DbSession,
    date_from: dt.date | None = None,
    date_to: dt.date | None = None,
    months: Annotated[int, Query(ge=1, le=36)] = 12,
) -> DashboardOut:
    if date_from is None or date_to is None:
        start, end = service.month_bounds(dt.date.today())
        date_from, date_to = date_from or start, date_to or end
    if date_from > date_to:
        raise InvalidInput("A data inicial é posterior à final.")
    return await service.summary(session, ctx.workspace, date_from, date_to, months)


@router.get("/members", response_model=list[MemberSpending], summary="Quem gastou: por pessoa do grupo")
async def by_member(
    ctx: CurrentWorkspace, session: DbSession, date_from: dt.date | None = None, date_to: dt.date | None = None,
) -> list[MemberSpending]:
    if date_from is None or date_to is None:
        start, end = service.month_bounds(dt.date.today())
        date_from, date_to = date_from or start, date_to or end
    return await service.by_member(session, ctx.workspace.id, date_from, date_to)
