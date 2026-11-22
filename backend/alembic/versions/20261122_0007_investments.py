"""Fase 8: reserva de emergência e ações (provisionado)

Revision ID: 0007_investments
Revises: 0006_salary_promises
Create Date: 2026-11-22
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_investments"
down_revision: str | None = "0006_salary_promises"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "emergency_reserves",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("target_months", sa.SmallInteger(), nullable=False),
        sa.Column("target_amount_override", sa.Numeric(14, 2), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("workspace_id", name="pk_emergency_reserves"),
        sa.ForeignKeyConstraint(
            ["workspace_id"], ["workspaces.id"], name="fk_emergency_reserves_workspace_id_workspaces",
            ondelete="CASCADE",
        ),
    )
    op.create_table(
        "reserve_movements",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("note", sa.String(200), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_reserve_movements"),
        sa.ForeignKeyConstraint(
            ["workspace_id"], ["workspaces.id"], name="fk_reserve_movements_workspace_id_workspaces",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_reserve_movements_created_by_users", ondelete="SET NULL"
        ),
    )
    op.create_index("ix_reserve_movements_workspace_id", "reserve_movements", ["workspace_id"])
    op.create_table(
        "stock_positions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("ticker", sa.String(12), nullable=False),
        sa.Column("quantity", sa.Numeric(20, 6), nullable=False),
        sa.Column("average_price", sa.Numeric(14, 4), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_stock_positions"),
        sa.ForeignKeyConstraint(
            ["workspace_id"], ["workspaces.id"], name="fk_stock_positions_workspace_id_workspaces",
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_stock_positions_workspace_id", "stock_positions", ["workspace_id"])


def downgrade() -> None:
    op.drop_table("stock_positions")
    op.drop_table("reserve_movements")
    op.drop_table("emergency_reserves")
