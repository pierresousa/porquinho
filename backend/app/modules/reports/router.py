import datetime as dt

from fastapi import APIRouter

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.reports import service
from app.modules.reports.schemas import ReportOut
from app.shared.errors import InvalidInput

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("", response_model=ReportOut, summary="Ganhos e gastos de um período (padrão: ano atual)")
async def report(
    ctx: CurrentWorkspace,
    session: DbSession,
    date_from: dt.date | None = None,
    date_to: dt.date | None = None,
    year: int | None = None,
) -> ReportOut:
    if year is not None:
        if not 2000 <= year <= 2100:
            raise InvalidInput("Ano inválido.")
        date_from, date_to = dt.date(year, 1, 1), dt.date(year, 12, 31)
    today = dt.date.today()
    date_from = date_from or dt.date(today.year, 1, 1)
    date_to = date_to or dt.date(today.year, 12, 31)
    if date_from > date_to:
        raise InvalidInput("A data inicial é posterior à final.")
    if len(service.month_list(date_from, date_to)) > service.MAX_MONTHS:
        raise InvalidInput("Escolha um período de até 5 anos.")
    return await service.report(session, ctx.workspace.id, date_from, date_to)
