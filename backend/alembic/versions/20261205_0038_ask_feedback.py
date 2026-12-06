"""Perguntar: sugestões enviadas pelas pessoas (sem usuário, sem números)

Revision ID: 0038_ask_feedback
Revises: 0037_envelope_target_date
"""

import sqlalchemy as sa
from alembic import op

revision = "0038_ask_feedback"
down_revision = "0037_envelope_target_date"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ask_feedback",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("question", sa.String(300), nullable=False),
        sa.Column("interpretation", sa.String(300)),
        sa.Column("comment", sa.String(300)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("ask_feedback")
