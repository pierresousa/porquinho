"""Fase 4: categorização com retroalimentação

Revision ID: 0004_categorization
Revises: 0003_imports
Create Date: 2026-11-22
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_categorization"
down_revision: str | None = "0003_imports"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "categorization_rules",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("match_type", sa.String(10), nullable=False),
        sa.Column("category_kind", sa.String(10), nullable=False),
        sa.Column("pattern", sa.String(120), nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=False),
        sa.Column("confirmations", sa.Integer(), nullable=False),
        sa.Column("corrections", sa.Integer(), nullable=False),
        sa.Column("hits", sa.Integer(), nullable=False),
        sa.Column("confidence", sa.Numeric(4, 3), nullable=False),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_categorization_rules"),
        sa.ForeignKeyConstraint(
            ["workspace_id"], ["workspaces.id"],
            name="fk_categorization_rules_workspace_id_workspaces", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["category_id"], ["categories.id"],
            name="fk_categorization_rules_category_id_categories", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"],
            name="fk_categorization_rules_created_by_users", ondelete="SET NULL",
        ),
        sa.UniqueConstraint(
            "workspace_id", "match_type", "category_kind", "pattern",
            name="uq_categorization_rules_workspace_match",
        ),
    )
    op.create_index("ix_categorization_rules_workspace_id", "categorization_rules", ["workspace_id"])

    op.create_table(
        "categorization_feedback",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("transaction_id", sa.Uuid(), nullable=True),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("merchant_key", sa.String(120), nullable=False),
        sa.Column("suggested_category_id", sa.Uuid(), nullable=True),
        sa.Column("final_category_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(12), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_categorization_feedback"),
        sa.ForeignKeyConstraint(
            ["workspace_id"], ["workspaces.id"],
            name="fk_categorization_feedback_workspace_id_workspaces", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["transaction_id"], ["transactions.id"],
            name="fk_categorization_feedback_transaction_id_transactions", ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"],
            name="fk_categorization_feedback_user_id_users", ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["suggested_category_id"], ["categories.id"],
            name="fk_categorization_feedback_suggested_category_id_categories", ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["final_category_id"], ["categories.id"],
            name="fk_categorization_feedback_final_category_id_categories", ondelete="SET NULL",
        ),
    )
    op.create_index("ix_categorization_feedback_workspace_id", "categorization_feedback", ["workspace_id"])


def downgrade() -> None:
    op.drop_table("categorization_feedback")
    op.drop_table("categorization_rules")
