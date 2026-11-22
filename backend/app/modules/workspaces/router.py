from fastapi import APIRouter

from app.core.deps import CurrentUser, CurrentWorkspace, DbSession
from app.modules.workspaces import service
from app.modules.workspaces.models import MemberRole, WorkspaceType
from app.modules.workspaces.schemas import WorkspaceOut, WorkspaceUpdate
from app.shared.errors import Forbidden, InvalidInput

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


@router.patch("/current", response_model=WorkspaceOut, summary="Atualiza o workspace ativo (meta de economia, nome)")
async def update_current_workspace(
    payload: WorkspaceUpdate, ctx: CurrentWorkspace, session: DbSession
) -> WorkspaceOut:
    if ctx.role not in {MemberRole.owner, MemberRole.admin}:
        raise Forbidden("Só o dono ou um admin pode alterar este espaço.")
    changes = payload.model_dump(exclude_unset=True)
    workspace = ctx.workspace
    if "name" in changes:
        if workspace.type == WorkspaceType.personal:
            raise InvalidInput("O espaço pessoal não pode ser renomeado.")
        if changes["name"]:
            workspace.name = changes["name"]
    if "savings_goal_pct" in changes:
        workspace.savings_goal_pct = changes["savings_goal_pct"]
    await session.commit()
    return WorkspaceOut.build(workspace, ctx.role)
