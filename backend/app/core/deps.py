"""Dependências compartilhadas: sessão, usuário autenticado e workspace ativo."""

import uuid
from dataclasses import dataclass
from typing import Annotated

import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.security import decode_access_token
from app.modules.auth.models import User
from app.modules.workspaces import service as workspace_service
from app.modules.workspaces.models import MemberRole, Workspace

DbSession = Annotated[AsyncSession, Depends(get_session)]

_bearer = HTTPBearer(auto_error=False)

_UNAUTHORIZED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Sessão inválida ou expirada.",
    headers={"WWW-Authenticate": "Bearer"},
)


async def get_current_user(
    session: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None:
        raise _UNAUTHORIZED
    try:
        user_id = decode_access_token(credentials.credentials)
    except jwt.PyJWTError:
        raise _UNAUTHORIZED from None
    user = await session.get(User, user_id)
    if user is None:
        raise _UNAUTHORIZED
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


@dataclass(frozen=True)
class WorkspaceContext:
    user: User
    workspace: Workspace
    role: MemberRole


async def get_workspace_context(
    request: Request,
    session: DbSession,
    user: CurrentUser,
    x_workspace_id: Annotated[uuid.UUID | None, Header()] = None,
) -> WorkspaceContext:
    """Resolve o workspace ativo a partir do header ``X-Workspace-Id``.

    Sem header, usa o workspace pessoal. Workspace de que o usuário não é
    membro responde 404 (não revela que ele existe).
    """
    if x_workspace_id is None:
        membership = await workspace_service.get_personal_membership(session, user.id)
    else:
        membership = await workspace_service.get_membership(session, user.id, x_workspace_id)
    if membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace não encontrado.")
    workspace, role = membership
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        # Alterou algo no espaço: os cálculos guardados (patrimônio, ações, cripto) ficam velhos.
        from app.modules.viewcache import service as viewcache

        await viewcache.invalidate(workspace.id, session)
    return WorkspaceContext(user=user, workspace=workspace, role=role)


CurrentWorkspace = Annotated[WorkspaceContext, Depends(get_workspace_context)]
