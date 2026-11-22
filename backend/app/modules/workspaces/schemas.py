import uuid
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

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
