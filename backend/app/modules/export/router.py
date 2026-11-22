import datetime as dt
import json
import re

from fastapi import APIRouter, Response

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.export import service

router = APIRouter(prefix="/export", tags=["export"])


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "porquinho"


@router.get("/transactions.csv", summary="Transações do espaço ativo em CSV (Excel)")
async def transactions_csv(
    ctx: CurrentWorkspace, session: DbSession, date_from: dt.date | None = None, date_to: dt.date | None = None
) -> Response:
    content = await service.transactions_csv(session, ctx.workspace.id, date_from, date_to)
    filename = f"porquinho-{_slug(ctx.workspace.name)}-transacoes-{dt.date.today().isoformat()}.csv"
    return Response(
        content=content.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/backup.json", summary="Backup completo do espaço ativo (JSON)")
async def backup_json(ctx: CurrentWorkspace, session: DbSession) -> Response:
    data = await service.backup(session, ctx.workspace)
    filename = f"porquinho-{_slug(ctx.workspace.name)}-backup-{dt.date.today().isoformat()}.json"
    return Response(
        content=json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
