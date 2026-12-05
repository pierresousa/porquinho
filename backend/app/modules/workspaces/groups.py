"""Grupos compartilhados: criação, convites por link e membros.

Papéis:
- **owner** (dono): tudo, inclusive excluir o grupo e mudar papéis;
- **admin**: convida, remove membros comuns, altera meta e nome;
- **member**: lança e edita dados financeiros do grupo; pode sair quando quiser.
"""

import datetime as dt
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import WorkspaceContext
from app.core.security import hash_token, new_refresh_token
from app.modules.auth.models import User
from app.modules.workspaces.models import (
    MemberRole,
    Workspace,
    WorkspaceInvite,
    WorkspaceMember,
    WorkspaceType,
)
from app.shared.errors import Conflict, Forbidden, InvalidInput, NotFound

INVITE_TTL = dt.timedelta(days=7)
MAX_GROUPS_PER_USER = 20
ADMINS = {MemberRole.owner, MemberRole.admin}


def _now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def _require_group(ctx: WorkspaceContext) -> None:
    if ctx.workspace.type != WorkspaceType.group:
        raise InvalidInput("O espaço pessoal não tem membros. Crie um grupo para compartilhar.")


def _require_admin(ctx: WorkspaceContext) -> None:
    _require_group(ctx)
    if ctx.role not in ADMINS:
        raise Forbidden("Só o dono ou um admin do grupo pode fazer isso.")


# ------------------------------------------------------------------ grupos


async def create_group(session: AsyncSession, user: User, name: str) -> Workspace:
    owned = await session.scalar(
        select(func.count())
        .select_from(Workspace)
        .where(Workspace.owner_id == user.id, Workspace.type == WorkspaceType.group)
    )
    if (owned or 0) >= MAX_GROUPS_PER_USER:
        raise InvalidInput(f"Limite de {MAX_GROUPS_PER_USER} grupos por pessoa.")
    workspace = Workspace(name=name, type=WorkspaceType.group, owner_id=user.id)
    session.add(workspace)
    await session.flush()
    session.add(WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role=MemberRole.owner))
    await session.flush()
    return workspace


async def delete_group(session: AsyncSession, ctx: WorkspaceContext, confirm_name: str) -> None:
    _require_group(ctx)
    if ctx.role != MemberRole.owner:
        raise Forbidden("Só o dono pode excluir o grupo.")
    if confirm_name.strip() != ctx.workspace.name:
        raise InvalidInput("Digite o nome do grupo exatamente como aparece para confirmar.")
    # ON DELETE CASCADE no banco remove membros, contas, transações e regras do grupo.
    await session.delete(ctx.workspace)
    await session.flush()


# ----------------------------------------------------------------- membros


async def list_members(session: AsyncSession, workspace_id: uuid.UUID) -> list[tuple[User, WorkspaceMember]]:
    rows = await session.execute(
        select(User, WorkspaceMember)
        .join(WorkspaceMember, WorkspaceMember.user_id == User.id)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .order_by(WorkspaceMember.joined_at)
    )
    return [(u, m) for u, m in rows]


async def _membership(session: AsyncSession, workspace_id: uuid.UUID, user_id: uuid.UUID) -> WorkspaceMember:
    member = await session.get(WorkspaceMember, (workspace_id, user_id))
    if member is None:
        raise NotFound("Membro não encontrado.")
    return member


async def change_role(session: AsyncSession, ctx: WorkspaceContext, user_id: uuid.UUID, role: str) -> WorkspaceMember:
    _require_group(ctx)
    if ctx.role != MemberRole.owner:
        raise Forbidden("Só o dono pode mudar papéis.")
    member = await _membership(session, ctx.workspace.id, user_id)
    if member.role == MemberRole.owner:
        raise Forbidden("O papel do dono não pode ser alterado.")
    member.role = MemberRole(role)
    await session.flush()
    return member


async def remove_member(session: AsyncSession, ctx: WorkspaceContext, user_id: uuid.UUID) -> None:
    """Remove alguém do grupo — ou sai do grupo, quando ``user_id`` é o próprio usuário.

    Os lançamentos feitos pela pessoa continuam no grupo (com o nome dela)."""
    _require_group(ctx)
    member = await _membership(session, ctx.workspace.id, user_id)
    leaving = user_id == ctx.user.id
    if member.role == MemberRole.owner:
        raise Forbidden(
            "O dono não pode sair do grupo. Exclua o grupo ou peça para transferirmos a posse."
            if leaving
            else "O dono não pode ser removido."
        )
    if not leaving:
        if ctx.role not in ADMINS:
            raise Forbidden("Só o dono ou um admin pode remover membros.")
        if ctx.role == MemberRole.admin and member.role == MemberRole.admin:
            raise Forbidden("Um admin não pode remover outro admin.")
    await session.delete(member)
    # As contas pessoais que a pessoa compartilhava com o grupo deixam de aparecer nele.
    from app.modules.accounts.service import drop_member_shares

    await drop_member_shares(session, ctx.workspace.id, user_id)
    await session.flush()


# ---------------------------------------------------------------- convites


def invite_status(invite: WorkspaceInvite, now: dt.datetime | None = None) -> str:
    now = now or _now()
    if invite.revoked_at is not None:
        return "revoked"
    if invite.accepted_at is not None:
        return "used"
    if invite.expires_at <= now:
        return "expired"
    return "valid"


async def create_invite(
    session: AsyncSession, ctx: WorkspaceContext, email: str | None, role: str
) -> tuple[WorkspaceInvite, str]:
    _require_admin(ctx)
    if role == "admin" and ctx.role != MemberRole.owner:
        raise Forbidden("Só o dono pode convidar admins.")
    raw = new_refresh_token()  # 64 caracteres aleatórios, seguros para URL
    invite = WorkspaceInvite(
        workspace_id=ctx.workspace.id,
        token_hash=hash_token(raw),
        email=email.strip().lower() if email else None,
        role=role,
        invited_by=ctx.user.id,
        created_at=_now(),
        expires_at=_now() + INVITE_TTL,
    )
    session.add(invite)
    await session.flush()
    return invite, raw


async def list_pending_invites(session: AsyncSession, workspace_id: uuid.UUID) -> list[tuple[WorkspaceInvite, str | None]]:
    rows = await session.execute(
        select(WorkspaceInvite, User.name)
        .outerjoin(User, User.id == WorkspaceInvite.invited_by)
        .where(
            WorkspaceInvite.workspace_id == workspace_id,
            WorkspaceInvite.accepted_at.is_(None),
            WorkspaceInvite.revoked_at.is_(None),
            WorkspaceInvite.expires_at > _now(),
        )
        .order_by(WorkspaceInvite.created_at.desc())
    )
    return [(i, n) for i, n in rows]


async def revoke_invite(session: AsyncSession, ctx: WorkspaceContext, invite_id: uuid.UUID) -> None:
    _require_admin(ctx)
    invite = await session.scalar(
        select(WorkspaceInvite).where(
            WorkspaceInvite.id == invite_id, WorkspaceInvite.workspace_id == ctx.workspace.id
        )
    )
    if invite is None:
        raise NotFound("Convite não encontrado.")
    if invite.revoked_at is None and invite.accepted_at is None:
        invite.revoked_at = _now()
        await session.flush()


async def find_invite(session: AsyncSession, raw_token: str):
    row = (
        await session.execute(
            select(WorkspaceInvite, Workspace, User.name)
            .join(Workspace, Workspace.id == WorkspaceInvite.workspace_id)
            .outerjoin(User, User.id == WorkspaceInvite.invited_by)
            .where(WorkspaceInvite.token_hash == hash_token(raw_token))
        )
    ).first()
    if row is None:
        raise NotFound("Convite não encontrado.")
    return row  # (invite, workspace, inviter_name)


async def accept_invite(session: AsyncSession, user: User, raw_token: str) -> Workspace:
    invite, workspace, _ = await find_invite(session, raw_token)
    already = await session.get(WorkspaceMember, (workspace.id, user.id))
    if already is not None:
        return workspace  # já é membro: aceitar de novo não faz mal

    status = invite_status(invite)
    if status == "expired":
        raise Conflict("Este convite expirou. Peça um novo link.")
    if status == "used":
        raise Conflict("Este convite já foi usado. Cada link vale para uma pessoa.")
    if status == "revoked":
        raise Conflict("Este convite foi cancelado.")
    if invite.email and invite.email != user.email:
        raise Forbidden("Este convite é para outro e-mail.")

    session.add(WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role=MemberRole(invite.role)))
    invite.accepted_at = _now()
    invite.accepted_by = user.id
    await session.flush()
    return workspace
