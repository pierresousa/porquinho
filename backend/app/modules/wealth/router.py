import datetime as dt

from fastapi import APIRouter, Query

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.wealth import service
from app.modules.wealth.schemas import TaxReportOut, WealthOut

router = APIRouter(tags=["wealth"])


@router.get("/wealth", response_model=WealthOut, summary="Patrimônio total (e histórico mensal)")
async def wealth(ctx: CurrentWorkspace, session: DbSession) -> WealthOut:
    return await service.overview(session, ctx)


@router.get("/tax-report", response_model=TaxReportOut, summary="Rascunho para a declaração do IR")
async def tax_report(
    ctx: CurrentWorkspace, session: DbSession, year: int = Query(default_factory=lambda: dt.date.today().year - 1,
                                                                 ge=2015, le=2100),
) -> TaxReportOut:
    return await service.tax_report(session, ctx, year)
