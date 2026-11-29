"""Lembretes por e-mail e sugestões de contas fixas

Revision ID: 0019_reminders_suggestions
Revises: 0018_category_budgets
Create Date: 2026-11-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0019_reminders_suggestions"
down_revision: str | None = "0018_category_budgets"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("notify_email", sa.Boolean(), server_default=sa.text("true"), nullable=False))
    op.create_table(
        "notification_log",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("key", sa.String(120), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_notification_log"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_notification_log_user_id_users", ondelete="CASCADE"),
        sa.UniqueConstraint("user_id", "key", name="uq_notification_log_user_key"),
    )
    op.create_index("ix_notification_log_user_id", "notification_log", ["user_id"])
    op.create_table(
        "bill_suggestion_dismissals",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("key", sa.String(80), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_bill_suggestion_dismissals"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"],
                                name="fk_bill_suggestion_dismissals_workspace_id_workspaces", ondelete="CASCADE"),
    )
    op.create_index("ix_bill_suggestion_dismissals_workspace_id", "bill_suggestion_dismissals", ["workspace_id"])


def downgrade() -> None:
    op.drop_table("bill_suggestion_dismissals")
    op.drop_table("notification_log")
    op.drop_column("users", "notify_email")
