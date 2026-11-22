"""Fase 3: importação de extratos

Revision ID: 0003_imports
Revises: 0002_accounts_categories_tx
Create Date: 2026-11-22
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_imports"
down_revision: str | None = "0002_accounts_categories_tx"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "import_batches",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("institution", sa.String(30), nullable=False),
        sa.Column("file_format", sa.String(10), nullable=False),
        sa.Column("statement_kind", sa.String(20), nullable=False),
        sa.Column("file_sha256", sa.String(64), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=True),
        sa.Column("period_end", sa.Date(), nullable=True),
        sa.Column("rows_total", sa.Integer(), nullable=False),
        sa.Column("rows_imported", sa.Integer(), nullable=False),
        sa.Column("rows_skipped", sa.Integer(), nullable=False),
        sa.Column("reverted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_import_batches"),
        sa.ForeignKeyConstraint(
            ["workspace_id"], ["workspaces.id"],
            name="fk_import_batches_workspace_id_workspaces", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["account_id"], ["financial_accounts.id"],
            name="fk_import_batches_account_id_financial_accounts",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"],
            name="fk_import_batches_created_by_users", ondelete="SET NULL",
        ),
    )
    op.create_index("ix_import_batches_workspace_id", "import_batches", ["workspace_id"])
    op.create_index("ix_import_batches_account_id", "import_batches", ["account_id"])

    op.add_column("transactions", sa.Column("import_batch_id", sa.Uuid(), nullable=True))
    op.add_column("transactions", sa.Column("dedup_hash", sa.String(64), nullable=True))
    op.add_column("transactions", sa.Column("external_id", sa.String(100), nullable=True))
    op.create_foreign_key(
        "fk_transactions_import_batch_id_import_batches",
        "transactions", "import_batches", ["import_batch_id"], ["id"], ondelete="SET NULL",
    )
    op.create_index("ix_transactions_import_batch_id", "transactions", ["import_batch_id"])
    op.create_index(
        "uq_transactions_workspace_dedup_hash",
        "transactions",
        ["workspace_id", "dedup_hash"],
        unique=True,
        postgresql_where=sa.text("dedup_hash IS NOT NULL AND deleted_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_transactions_workspace_dedup_hash", table_name="transactions")
    op.drop_index("ix_transactions_import_batch_id", table_name="transactions")
    op.drop_constraint("fk_transactions_import_batch_id_import_batches", "transactions", type_="foreignkey")
    op.drop_column("transactions", "external_id")
    op.drop_column("transactions", "dedup_hash")
    op.drop_column("transactions", "import_batch_id")
    op.drop_table("import_batches")
