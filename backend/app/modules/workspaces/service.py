import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.workspaces.models import MemberRole, Workspace, WorkspaceMember, WorkspaceType

PERSONAL_WORKSPACE_NAME = "Pessoal"


async def create_personal_workspace(session: AsyncSession, user_id: uuid.UUID) -> Workspace:
    workspace = Workspace(
        name=PERSONAL_WORKSPACE_NAME, type=WorkspaceType.personal, owner_id=user_id
    )
    session.add(workspace)
    await session.flush()
    session.add(WorkspaceMember(workspace_id=workspace.id, user_id=user_id, role=MemberRole.owner))
    await session.flush()
    return workspace


async def list_user_workspaces(
    session: AsyncSession, user_id: uuid.UUID
) -> list[tuple[Workspace, MemberRole]]:
    """Workspaces do usuário — o pessoal sempre primeiro."""
    result = await session.execute(
        select(Workspace, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == user_id)
        .order_by(Workspace.type, Workspace.created_at)
    )
    return [(ws, role) for ws, role in result.all()]


async def get_membership(
    session: AsyncSession, user_id: uuid.UUID, workspace_id: uuid.UUID
) -> tuple[Workspace, MemberRole] | None:
    result = await session.execute(
        select(Workspace, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == user_id, Workspace.id == workspace_id)
    )
    row = result.first()
    return (row[0], row[1]) if row else None


async def get_personal_membership(
    session: AsyncSession, user_id: uuid.UUID
) -> tuple[Workspace, MemberRole] | None:
    result = await session.execute(
        select(Workspace, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(
            WorkspaceMember.user_id == user_id,
            Workspace.owner_id == user_id,
            Workspace.type == WorkspaceType.personal,
        )
    )
    row = result.first()
    return (row[0], row[1]) if row else None
