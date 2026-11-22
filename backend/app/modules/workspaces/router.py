import uuid

from fastapi import APIRouter, Response, status

from app.core.deps import CurrentUser, CurrentWorkspace, DbSession
from app.modules.workspaces import groups, service
from app.modules.workspaces.models import MemberRole, WorkspaceMember, WorkspaceType
from app.modules.workspaces.schemas import (
    GroupCreate,
    GroupDelete,
    InviteCreate,
    InviteCreated,
    InviteOut,
    InvitePublic,
    MemberOut,
    RoleUpdate,
    WorkspaceOut,
    WorkspaceUpdate,
)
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


# ------------------------------------------------------------------ grupos


@router.post("", response_model=WorkspaceOut, status_code=status.HTTP_201_CREATED, summary="Criar grupo")
async def create_group(payload: GroupCreate, user: CurrentUser, session: DbSession) -> WorkspaceOut:
    workspace = await groups.create_group(session, user, payload.name)
    await session.commit()
    return WorkspaceOut.build(workspace, MemberRole.owner)


@router.delete("/current", status_code=status.HTTP_204_NO_CONTENT, summary="Excluir o grupo ativo (só o dono)")
async def delete_group(payload: GroupDelete, ctx: CurrentWorkspace, session: DbSession) -> Response:
    await groups.delete_group(session, ctx, payload.confirm_name)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/current/members", response_model=list[MemberOut])
async def list_members(ctx: CurrentWorkspace, session: DbSession) -> list[MemberOut]:
    return [
        MemberOut(
            user_id=user.id,
            name=user.name,
            email=user.email,
            role=member.role,
            joined_at=member.joined_at,
            is_me=user.id == ctx.user.id,
        )
        for user, member in await groups.list_members(session, ctx.workspace.id)
    ]


@router.patch("/current/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def change_role(user_id: uuid.UUID, payload: RoleUpdate, ctx: CurrentWorkspace, session: DbSession) -> Response:
    await groups.change_role(session, ctx, user_id, payload.role)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/current/members/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remover membro (ou sair do grupo, usando o próprio id)",
)
async def remove_member(user_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession) -> Response:
    await groups.remove_member(session, ctx, user_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/current/invites", response_model=list[InviteOut])
async def list_invites(ctx: CurrentWorkspace, session: DbSession) -> list[InviteOut]:
    return [
        InviteOut(
            id=i.id, email=i.email, role=i.role, invited_by=name,
            created_at=i.created_at, expires_at=i.expires_at,
        )
        for i, name in await groups.list_pending_invites(session, ctx.workspace.id)
    ]


@router.post("/current/invites", response_model=InviteCreated, status_code=status.HTTP_201_CREATED)
async def create_invite(payload: InviteCreate, ctx: CurrentWorkspace, session: DbSession) -> InviteCreated:
    invite, token = await groups.create_invite(session, ctx, payload.email, payload.role)
    await session.commit()
    return InviteCreated(
        id=invite.id, email=invite.email, role=invite.role, invited_by=ctx.user.name,
        created_at=invite.created_at, expires_at=invite.expires_at, token=token,
    )


@router.delete("/current/invites/{invite_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_invite(invite_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession) -> Response:
    await groups.revoke_invite(session, ctx, invite_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --------------------------------------------------------- aceitar convite

invites_router = APIRouter(prefix="/invites", tags=["workspaces"])


@invites_router.get("/{token}", response_model=InvitePublic, summary="Dados públicos de um convite")
async def invite_info(token: str, session: DbSession) -> InvitePublic:
    invite, workspace, inviter = await groups.find_invite(session, token)
    return InvitePublic(
        workspace_name=workspace.name,
        invited_by=inviter.split(" ")[0] if inviter else None,
        expires_at=invite.expires_at,
        status=groups.invite_status(invite),
        restricted_to_email=invite.email is not None,
    )


@invites_router.post("/{token}/accept", response_model=WorkspaceOut)
async def accept_invite(token: str, user: CurrentUser, session: DbSession) -> WorkspaceOut:
    workspace = await groups.accept_invite(session, user, token)
    member = await session.get(WorkspaceMember, (workspace.id, user.id))
    await session.commit()
    return WorkspaceOut.build(workspace, member.role if member else MemberRole.member)
