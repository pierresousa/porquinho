import datetime as dt
import uuid

from fastapi import APIRouter, Query, Response

from app.core.deps import CurrentWorkspace, DbSession, WorkspaceContext
from app.modules.viewcache import service as viewcache
from app.modules.wealth import service
from app.modules.wealth.schemas import TaxReportOut, WealthAssetIn, WealthAssetOut, WealthOut
from app.modules.workspaces.models import Workspace

FRESH = dt.timedelta(minutes=5)

router = APIRouter(tags=["wealth"])


@router.get("/wealth", response_model=WealthOut, summary="Patrimônio total (e histórico mensal)")
async def wealth(ctx: CurrentWorkspace, session: DbSession, refresh: bool = False) -> WealthOut:
    async def compute(s, ws_id):
        workspace = await s.get(Workspace, ws_id)
        result = await service.overview(s, WorkspaceContext(user=ctx.user, workspace=workspace, role=ctx.role))
        await s.flush()
        return result

    return await viewcache.get(session, ctx.workspace.id, "wealth", WealthOut, compute, FRESH, refresh)


@router.get("/tax-report", response_model=TaxReportOut, summary="Rascunho para a declaração do IR")
async def tax_report(
    ctx: CurrentWorkspace, session: DbSession, year: int = Query(default_factory=lambda: dt.date.today().year - 1,
                                                                 ge=2015, le=2100),
) -> TaxReportOut:
    return await service.tax_report(session, ctx, year)


@router.get("/wealth/assets", response_model=list[WealthAssetOut], summary="Bens: imóveis, veículos…")
async def goods(ctx: CurrentWorkspace, session: DbSession) -> list[WealthAssetOut]:
    return await service.list_goods(session, ctx.workspace.id)


@router.post("/wealth/assets", response_model=list[WealthAssetOut], status_code=201)
async def add_good(data: WealthAssetIn, ctx: CurrentWorkspace, session: DbSession) -> list[WealthAssetOut]:
    await service.save_good(session, ctx.workspace.id, data)
    await session.commit()
    return await service.list_goods(session, ctx.workspace.id)


@router.put("/wealth/assets/{asset_id}", response_model=list[WealthAssetOut])
async def update_good(asset_id: uuid.UUID, data: WealthAssetIn, ctx: CurrentWorkspace,
                      session: DbSession) -> list[WealthAssetOut]:
    await service.save_good(session, ctx.workspace.id, data, asset_id)
    await session.commit()
    return await service.list_goods(session, ctx.workspace.id)


@router.delete("/wealth/assets/{asset_id}", status_code=204)
async def delete_good(asset_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession) -> Response:
    await service.delete_good(session, ctx.workspace.id, asset_id)
    await session.commit()
    return Response(status_code=204)
