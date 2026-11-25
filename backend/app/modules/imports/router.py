import uuid
from typing import Annotated
from urllib.parse import unquote

from fastapi import APIRouter, Header, Query, Request

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.imports import service
from app.modules.imports.schemas import (
    ImportBatchOut,
    ImportCommitIn,
    ImportCommitOut,
    ImportPreviewOut,
)

router = APIRouter(prefix="/imports", tags=["imports"])

_BINARY_BODY = {
    "requestBody": {
        "required": True,
        "content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}},
    }
}


@router.post(
    "/preview",
    response_model=ImportPreviewOut,
    openapi_extra=_BINARY_BODY,
    summary="Lê o extrato (em memória) e devolve os lançamentos para revisão — não grava nada",
)
async def preview(
    request: Request,
    ctx: CurrentWorkspace,
    session: DbSession,
    account_id: uuid.UUID,
    x_file_password: Annotated[str | None, Header()] = None,
) -> ImportPreviewOut:
    data = await service.read_upload(request)
    password = unquote(x_file_password) if x_file_password else None
    return await service.preview(session, ctx, account_id, data, password)


@router.post("/commit", response_model=ImportCommitOut, status_code=201)
async def commit(payload: ImportCommitIn, ctx: CurrentWorkspace, session: DbSession) -> ImportCommitOut:
    result = await service.commit(session, ctx, payload)
    await session.commit()
    return result


@router.get("", response_model=list[ImportBatchOut], summary="Histórico de importações (mais recentes primeiro)")
async def list_imports(
    ctx: CurrentWorkspace,
    session: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ImportBatchOut]:
    return await service.list_batches(session, ctx.workspace.id, limit, offset)


@router.delete("/{batch_id}", summary="Desfaz uma importação")
async def revert(batch_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession) -> dict[str, int]:
    removed = await service.revert_batch(session, ctx.workspace.id, batch_id)
    await session.commit()
    return {"removed": removed}
