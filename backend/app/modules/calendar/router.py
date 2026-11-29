import datetime as dt
from decimal import Decimal

from fastapi import APIRouter

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.calendar import service
from app.modules.calendar.schemas import CalendarOut
from app.modules.insights.service import first_of, parse_month

router = APIRouter(prefix="/calendar", tags=["calendar"])


@router.get("", response_model=CalendarOut, summary="Vencimentos do mês: contas, faturas, prestações e DARF")
async def month(ctx: CurrentWorkspace, session: DbSession, month: str | None = None) -> CalendarOut:
    m = parse_month(month, first_of(dt.date.today()))
    events = await service.month(session, ctx.workspace.id, m)
    due = sum((e.amount for e in events if e.status == "due"), Decimal("0"))
    return CalendarOut(month=m.strftime("%Y-%m"), events=events, total_due=due)
