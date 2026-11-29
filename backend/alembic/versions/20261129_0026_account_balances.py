"""Saldo das contas (fotos informadas ou lidas do extrato)

Revision ID: 0026_account_balances
Revises: 0025_account_owner
Create Date: 2026-11-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0026_account_balances"
down_revision: str | None = "0025_account_owner"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "account_balances",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("source", sa.String(10), nullable=False),
        sa.Column("import_batch_id", sa.Uuid(), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_account_balances"),
        sa.ForeignKeyConstraint(["account_id"], ["financial_accounts.id"],
                                name="fk_account_balances_account_id_financial_accounts", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["import_batch_id"], ["import_batches.id"],
                                name="fk_account_balances_import_batch_id_import_batches", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_account_balances_created_by_users",
                                ondelete="SET NULL"),
    )
    op.create_index("ix_account_balances_account_id", "account_balances", ["account_id"])
    op.add_column("net_worth_snapshots", sa.Column("cash", sa.Numeric(16, 2), server_default="0", nullable=False))


def downgrade() -> None:
    op.drop_column("net_worth_snapshots", "cash")
    op.drop_table("account_balances")
