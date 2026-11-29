"""Orçamentos por categoria

Revision ID: 0018_category_budgets
Revises: 0017_terms_acceptance
Create Date: 2026-11-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0018_category_budgets"
down_revision: str | None = "0017_terms_acceptance"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "category_budgets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_category_budgets"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name="fk_category_budgets_workspace_id_workspaces",
                                ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"], name="fk_category_budgets_category_id_categories",
                                ondelete="CASCADE"),
        sa.UniqueConstraint("workspace_id", "category_id", name="uq_category_budgets_workspace_category"),
    )
    op.create_index("ix_category_budgets_workspace_id", "category_budgets", ["workspace_id"])


def downgrade() -> None:
    op.drop_table("category_budgets")
