"""Períodos salvos de preço médio (cripto)

Revision ID: 0016_crypto_periods
Revises: 0015_split_among_all
Create Date: 2026-11-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0016_crypto_periods"
down_revision: str | None = "0015_split_among_all"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "crypto_periods",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(60), nullable=False),
        sa.Column("date_from", sa.Date(), nullable=False),
        sa.Column("date_to", sa.Date(), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_crypto_periods"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name="fk_crypto_periods_workspace_id_workspaces",
                                ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_crypto_periods_created_by_users",
                                ondelete="SET NULL"),
    )
    op.create_index("ix_crypto_periods_workspace_id", "crypto_periods", ["workspace_id"])


def downgrade() -> None:
    op.drop_table("crypto_periods")
