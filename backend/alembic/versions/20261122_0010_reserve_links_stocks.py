"""Fase 13: reserva vinculada a lançamentos e módulo de ações

Revision ID: 0010_reserve_links_stocks
Revises: 0009_planning_financing
Create Date: 2026-11-22
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010_reserve_links_stocks"
down_revision: str | None = "0009_planning_financing"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def upgrade() -> None:
    op.add_column("reserve_movements", sa.Column("kind", sa.String(10), server_default="deposit", nullable=False))
    op.add_column("reserve_movements", sa.Column("transaction_id", sa.Uuid(), nullable=True))
    op.add_column("reserve_movements", sa.Column("transaction_original_kind", sa.String(20), nullable=True))
    op.create_foreign_key(
        "fk_reserve_movements_transaction_id_transactions", "reserve_movements", "transactions",
        ["transaction_id"], ["id"], ondelete="SET NULL",
    )
    op.create_unique_constraint("uq_reserve_movements_transaction_id", "reserve_movements", ["transaction_id"])
    op.execute("UPDATE reserve_movements SET kind = 'withdraw' WHERE amount < 0")

    op.drop_table("stock_positions")
    op.create_table(
        "stock_trades",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("ticker", sa.String(12), nullable=False),
        sa.Column("asset_type", sa.String(6), nullable=False),
        sa.Column("side", sa.String(6), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("quantity", sa.Numeric(20, 6), nullable=False),
        sa.Column("price", sa.Numeric(16, 6), nullable=False),
        sa.Column("fees", sa.Numeric(14, 2), nullable=False),
        sa.Column("note", sa.String(200), nullable=True),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_stock_trades"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name="fk_stock_trades_workspace_id_workspaces", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_stock_trades_created_by_users", ondelete="SET NULL"),
    )
    op.create_index("ix_stock_trades_workspace_id", "stock_trades", ["workspace_id"])
    op.create_index("ix_stock_trades_ticker", "stock_trades", ["ticker"])
    op.create_table(
        "stock_incomes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("ticker", sa.String(12), nullable=False),
        sa.Column("kind", sa.String(12), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("note", sa.String(200), nullable=True),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_stock_incomes"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name="fk_stock_incomes_workspace_id_workspaces", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_stock_incomes_created_by_users", ondelete="SET NULL"),
    )
    op.create_index("ix_stock_incomes_workspace_id", "stock_incomes", ["workspace_id"])
    op.create_table(
        "stock_quotes",
        sa.Column("ticker", sa.String(12), nullable=False),
        sa.Column("name", sa.String(120), nullable=True),
        sa.Column("price", sa.Numeric(16, 6), nullable=False),
        sa.Column("previous_close", sa.Numeric(16, 6), nullable=True),
        sa.Column("source", sa.String(20), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("ticker", name="pk_stock_quotes"),
    )


def downgrade() -> None:
    op.drop_table("stock_quotes")
    op.drop_table("stock_incomes")
    op.drop_table("stock_trades")
    op.create_table(
        "stock_positions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("ticker", sa.String(12), nullable=False),
        sa.Column("quantity", sa.Numeric(20, 6), nullable=False),
        sa.Column("average_price", sa.Numeric(14, 4), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_stock_positions"),
    )
    op.drop_constraint("uq_reserve_movements_transaction_id", "reserve_movements", type_="unique")
    op.drop_constraint("fk_reserve_movements_transaction_id_transactions", "reserve_movements", type_="foreignkey")
    op.drop_column("reserve_movements", "transaction_original_kind")
    op.drop_column("reserve_movements", "transaction_id")
    op.drop_column("reserve_movements", "kind")
