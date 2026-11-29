"""Objetivos com prazo

Revision ID: 0020_savings_goals
Revises: 0019_reminders_suggestions
Create Date: 2026-11-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0020_savings_goals"
down_revision: str | None = "0019_reminders_suggestions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "savings_goals",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("icon", sa.String(16), nullable=True),
        sa.Column("target_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("target_date", sa.Date(), nullable=False),
        sa.Column("saved_amount", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("achieved_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_savings_goals"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name="fk_savings_goals_workspace_id_workspaces",
                                ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_savings_goals_created_by_users",
                                ondelete="SET NULL"),
    )
    op.create_index("ix_savings_goals_workspace_id", "savings_goals", ["workspace_id"])


def downgrade() -> None:
    op.drop_table("savings_goals")
