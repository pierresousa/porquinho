import uuid
from decimal import Decimal

from pydantic import BaseModel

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
