"""Histórico mensal do patrimônio

Revision ID: 0022_net_worth
Revises: 0021_crypto_xpub_cost
Create Date: 2026-11-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0022_net_worth"
down_revision: str | None = "0021_crypto_xpub_cost"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    money = sa.Numeric(16, 2)
    op.create_table(
        "net_worth_snapshots",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("month", sa.Date(), nullable=False),
        sa.Column("reserve", money, nullable=False),
        sa.Column("stocks", money, nullable=False),
        sa.Column("crypto", money, nullable=False),
        sa.Column("debts", money, nullable=False),
        sa.Column("total", money, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_net_worth_snapshots"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name="fk_net_worth_snapshots_workspace_id_workspaces",
                                ondelete="CASCADE"),
        sa.UniqueConstraint("workspace_id", "month", name="uq_net_worth_snapshots_workspace_month"),
    )
    op.create_index("ix_net_worth_snapshots_workspace_id", "net_worth_snapshots", ["workspace_id"])


def downgrade() -> None:
    op.drop_table("net_worth_snapshots")
