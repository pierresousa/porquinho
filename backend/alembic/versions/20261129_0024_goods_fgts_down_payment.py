"""Bens no patrimônio, entrada do financiamento e FGTS para simulações

Revision ID: 0024_goods_fgts
Revises: 0023_push_split_link
Create Date: 2026-11-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0024_goods_fgts"
down_revision: str | None = "0023_push_split_link"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("financings", sa.Column("down_payment", sa.Numeric(14, 2), nullable=True))
    op.add_column("net_worth_snapshots",
                  sa.Column("goods", sa.Numeric(16, 2), server_default="0", nullable=False))
    op.create_table(
        "wealth_assets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("value", sa.Numeric(16, 2), nullable=False),
        sa.Column("purchase_value", sa.Numeric(16, 2), nullable=True),
        sa.Column("purchase_date", sa.Date(), nullable=True),
        sa.Column("financing_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_wealth_assets"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name="fk_wealth_assets_workspace_id_workspaces",
                                ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["financing_id"], ["financings.id"], name="fk_wealth_assets_financing_id_financings",
                                ondelete="SET NULL"),
    )
    op.create_index("ix_wealth_assets_workspace_id", "wealth_assets", ["workspace_id"])
    op.create_table(
        "fgts_holders",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("gross_salary", sa.Numeric(14, 2), nullable=False),
        sa.Column("balance", sa.Numeric(14, 2), server_default="0", nullable=False),
        sa.Column("balance_date", sa.Date(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_fgts_holders"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name="fk_fgts_holders_workspace_id_workspaces",
                                ondelete="CASCADE"),
    )
    op.create_index("ix_fgts_holders_workspace_id", "fgts_holders", ["workspace_id"])


def downgrade() -> None:
    op.drop_table("fgts_holders")
    op.drop_table("wealth_assets")
    op.drop_column("net_worth_snapshots", "goods")
    op.drop_column("financings", "down_payment")
