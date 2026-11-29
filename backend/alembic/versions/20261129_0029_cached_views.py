"""cache das telas pesadas (patrimônio, ações, cripto)

Revision ID: 0029_cached_views
Revises: 0028_split_tags
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0029_cached_views"
down_revision = "0028_split_tags"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cached_views",
        sa.Column("workspace_id", sa.Uuid(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("key", sa.String(40), primary_key=True),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("cached_views")
