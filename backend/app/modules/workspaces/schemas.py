import datetime as dt
import uuid
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, Field, StringConstraints

from app.modules.workspaces.models import MemberRole, Workspace, WorkspaceType


class WorkspaceOut(BaseModel):
    id: uuid.UUID
    name: str
    type: WorkspaceType
    role: MemberRole
    currency: str
    savings_goal_pct: Decimal | None

    @classmethod
    def build(cls, workspace: Workspace, role: MemberRole) -> "WorkspaceOut":
        return cls(
            id=workspace.id,
            name=workspace.name,
            type=workspace.type,
            role=role,
            currency=workspace.currency,
            savings_goal_pct=workspace.savings_goal_pct,
        )


class WorkspaceUpdate(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)] | None = None
    # Meta de economia: % mínima da renda que não deve ser gasta (null = sem meta).
    savings_goal_pct: Annotated[Decimal, Field(ge=0, le=95, max_digits=5, decimal_places=2)] | None = None


GroupName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class GroupCreate(BaseModel):
    name: GroupName


class GroupDelete(BaseModel):
    confirm_name: Annotated[str, StringConstraints(max_length=120)]


class MemberOut(BaseModel):
    user_id: uuid.UUID
    name: str
    email: str
    role: MemberRole
    joined_at: dt.datetime
    is_me: bool


class RoleUpdate(BaseModel):
    role: Literal["admin", "member"]


class InviteCreate(BaseModel):
    email: EmailStr | None = None
    role: Literal["admin", "member"] = "member"


class InviteOut(BaseModel):
    id: uuid.UUID
    email: str | None
    role: str
    invited_by: str | None
    created_at: dt.datetime
    expires_at: dt.datetime


class InviteCreated(InviteOut):
    token: str  # aparece só nesta resposta; o link é montado no frontend


class InvitePublic(BaseModel):
    workspace_name: str
    invited_by: str | None
    expires_at: dt.datetime
    status: Literal["valid", "expired", "used", "revoked"]
    restricted_to_email: bool
