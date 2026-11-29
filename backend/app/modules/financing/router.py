import uuid
from typing import Annotated
from urllib.parse import unquote

from fastapi import APIRouter, Header, Request, Response

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.financing import service
from app.modules.financing.schemas import (
    ExtraIn,
    ExtraSimulationIn,
    ExtraSimulationOut,
    FgtsHolderIn,
    FgtsHolderOut,
    PayoffIn,
    PayoffOut,
    FinancingDetail,
    FinancingIn,
    FinancingSummary,
    FinancingUpdate,
    ImportCommitIn,
    ImportCommitOut,
    ImportPreviewOut,
)
from app.modules.imports.service import read_upload

router = APIRouter(prefix="/financings", tags=["financings"])
fgts_router = APIRouter(prefix="/fgts", tags=["financings"])

_BINARY_BODY = {
    "requestBody": {
        "required": True,
        "content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}},
    }
}


@router.get("", response_model=list[FinancingSummary])
async def list_financings(ctx: CurrentWorkspace, session: DbSession) -> list[FinancingSummary]:
    return await service.list_summaries(session, ctx.workspace.id)


@router.post("", response_model=FinancingDetail, status_code=201)
async def create(data: FinancingIn, ctx: CurrentWorkspace, session: DbSession) -> FinancingDetail:
    f = await service.create(session, ctx, data)
    result = service.detail(f)
    await session.commit()
    return result


@router.post(
    "/import/preview",
    response_model=ImportPreviewOut,
    openapi_extra=_BINARY_BODY,
    summary="Lê o extrato do financiamento (em memória) — não grava nada",
)
async def import_preview(
    request: Request,
    ctx: CurrentWorkspace,
    session: DbSession,
    x_file_password: Annotated[str | None, Header()] = None,
) -> ImportPreviewOut:
    data = await read_upload(request)
    password = unquote(x_file_password) if x_file_password else None
    return await service.preview_import(session, ctx.workspace.id, data, password)


@router.post("/import", response_model=ImportCommitOut, status_code=201)
async def import_commit(payload: ImportCommitIn, ctx: CurrentWorkspace, session: DbSession) -> ImportCommitOut:
    result = await service.commit_import(session, ctx, payload)
    await session.commit()
    return result


@router.get("/{financing_id}", response_model=FinancingDetail)
async def get_detail(financing_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession) -> FinancingDetail:
    return service.detail(await service.get(session, ctx.workspace.id, financing_id))


@router.patch("/{financing_id}", response_model=FinancingDetail)
async def update(
    financing_id: uuid.UUID, data: FinancingUpdate, ctx: CurrentWorkspace, session: DbSession
) -> FinancingDetail:
    f = await service.update(session, await service.get(session, ctx.workspace.id, financing_id), data)
    result = service.detail(f)
    await session.commit()
    return result


@router.delete("/{financing_id}", status_code=204)
async def delete(financing_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession) -> Response:
    await service.remove(session, await service.get(session, ctx.workspace.id, financing_id))
    await session.commit()
    return Response(status_code=204)


@router.post("/{financing_id}/extras", response_model=FinancingDetail, status_code=201,
             summary="Registra uma amortização extraordinária")
async def add_extra(
    financing_id: uuid.UUID, data: ExtraIn, ctx: CurrentWorkspace, session: DbSession
) -> FinancingDetail:
    f = await service.get(session, ctx.workspace.id, financing_id)
    await service.add_extra(session, f, data)
    result = service.detail(f)
    await session.commit()
    return result


@router.delete("/{financing_id}/entries/{entry_id}", response_model=FinancingDetail)
async def delete_entry(
    financing_id: uuid.UUID, entry_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession
) -> FinancingDetail:
    f = await service.get(session, ctx.workspace.id, financing_id)
    await service.remove_entry(session, f, entry_id)
    result = service.detail(f)
    await session.commit()
    return result


@router.post("/{financing_id}/simulate-extra", response_model=ExtraSimulationOut,
             summary="E se eu amortizar? Compara prazo e juros com e sem a amortização")
async def simulate_extra(
    financing_id: uuid.UUID, data: ExtraSimulationIn, ctx: CurrentWorkspace, session: DbSession
) -> ExtraSimulationOut:
    return service.simulate_extra(await service.get(session, ctx.workspace.id, financing_id), data)


@router.post("/{financing_id}/payoff", response_model=PayoffOut,
             summary="Quitar mais cedo: amortizar todo mês, juntar na Selic ou usar o FGTS")
async def payoff(financing_id: uuid.UUID, data: PayoffIn, ctx: CurrentWorkspace, session: DbSession) -> PayoffOut:
    f = await service.get(session, ctx.workspace.id, financing_id)
    return await service.payoff_strategies(session, f, data)


@fgts_router.get("", response_model=list[FgtsHolderOut], summary="Pessoas CLT da casa (salário bruto e FGTS)")
async def list_fgts(ctx: CurrentWorkspace, session: DbSession) -> list[FgtsHolderOut]:
    return [service.fgts_out(h) for h in await service.list_fgts(session, ctx.workspace.id)]


@fgts_router.post("", response_model=list[FgtsHolderOut], status_code=201)
async def add_fgts(data: FgtsHolderIn, ctx: CurrentWorkspace, session: DbSession) -> list[FgtsHolderOut]:
    await service.save_fgts(session, ctx.workspace.id, data)
    await session.commit()
    return [service.fgts_out(h) for h in await service.list_fgts(session, ctx.workspace.id)]


@fgts_router.put("/{holder_id}", response_model=list[FgtsHolderOut])
async def update_fgts(holder_id: uuid.UUID, data: FgtsHolderIn, ctx: CurrentWorkspace,
                      session: DbSession) -> list[FgtsHolderOut]:
    await service.save_fgts(session, ctx.workspace.id, data, holder_id)
    await session.commit()
    return [service.fgts_out(h) for h in await service.list_fgts(session, ctx.workspace.id)]


@fgts_router.delete("/{holder_id}", status_code=204)
async def delete_fgts(holder_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession) -> Response:
    await service.delete_fgts(session, ctx.workspace.id, holder_id)
    await session.commit()
    return Response(status_code=204)
