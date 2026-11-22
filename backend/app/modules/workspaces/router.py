from fastapi import APIRouter

from app.core.deps import CurrentUser, CurrentWorkspace, DbSession
from app.modules.workspaces import service
from app.modules.workspaces.schemas import WorkspaceOut

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.get("", response_model=list[WorkspaceOut], summary="Listar meus workspaces")
async def list_workspaces(user: CurrentUser, session: DbSession) -> list[WorkspaceOut]:
    rows = await service.list_user_workspaces(session, user.id)
    return [WorkspaceOut.build(ws, role) for ws, role in rows]


@router.get(
    "/current",
    response_model=WorkspaceOut,
    summary="Workspace ativo (header X-Workspace-Id; sem header = pessoal)",
)
async def current_workspace(ctx: CurrentWorkspace) -> WorkspaceOut:
    return WorkspaceOut.build(ctx.workspace, ctx.role)
