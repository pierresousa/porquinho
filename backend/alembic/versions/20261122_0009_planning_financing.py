"""Fase 12: contas fixas e financiamentos

Revision ID: 0009_planning_financing
Revises: 0008_crypto
Create Date: 2026-11-22
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009_planning_financing"
down_revision: str | None = "0008_crypto"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MONEY = sa.Numeric(14, 2)
PCT = sa.Numeric(10, 6)


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "recurring_bills",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("description", sa.String(120), nullable=False),
        sa.Column("amount", MONEY, nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=True),
        sa.Column("day_of_month", sa.SmallInteger(), nullable=False),
        sa.Column("start_month", sa.Date(), nullable=False),
        sa.Column("end_month", sa.Date(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_recurring_bills"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name="fk_recurring_bills_workspace_id_workspaces", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_recurring_bills_created_by_users", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"], name="fk_recurring_bills_category_id_categories", ondelete="SET NULL"),
    )
    op.create_index("ix_recurring_bills_workspace_id", "recurring_bills", ["workspace_id"])

    op.create_table(
        "financings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("lender", sa.String(60), nullable=True),
        sa.Column("system", sa.String(10), nullable=False),
        sa.Column("principal", MONEY, nullable=False),
        sa.Column("annual_rate", PCT, nullable=False),
        sa.Column("term_months", sa.SmallInteger(), nullable=False),
        sa.Column("signed_on", sa.Date(), nullable=True),
        sa.Column("first_due", sa.Date(), nullable=False),
        sa.Column("index_name", sa.String(10), nullable=True),
        sa.Column("index_monthly_pct", PCT, server_default=sa.text("0"), nullable=False),
        sa.Column("monthly_fees", MONEY, server_default=sa.text("0"), nullable=False),
        sa.Column("property_value", MONEY, nullable=True),
        sa.Column("cet_pct", PCT, nullable=True),
        sa.Column("source", sa.String(10), server_default="manual", nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_financings"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name="fk_financings_workspace_id_workspaces", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_financings_created_by_users", ondelete="SET NULL"),
    )
    op.create_index("ix_financings_workspace_id", "financings", ["workspace_id"])

    op.create_table(
        "financing_entries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("financing_id", sa.Uuid(), nullable=False),
        sa.Column("key", sa.String(40), nullable=False),
        sa.Column("kind", sa.String(12), nullable=False),
        sa.Column("source", sa.String(10), server_default="import", nullable=False),
        sa.Column("number", sa.SmallInteger(), nullable=True),
        sa.Column("term", sa.SmallInteger(), nullable=True),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("amortization", MONEY, nullable=False),
        sa.Column("interest", MONEY, nullable=False),
        sa.Column("correction", MONEY, nullable=False),
        sa.Column("insurance", MONEY, nullable=False),
        sa.Column("fees", MONEY, nullable=False),
        sa.Column("total", MONEY, nullable=False),
        sa.Column("balance_after", MONEY, nullable=True),
        sa.Column("paid_on", sa.Date(), nullable=True),
        sa.Column("paid_amount", MONEY, nullable=True),
        sa.Column("index_factor", sa.Numeric(12, 8), nullable=True),
        sa.Column("extra_mode", sa.String(10), nullable=True),
        sa.Column("installments_reduced", sa.SmallInteger(), nullable=True),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_financing_entries"),
        sa.ForeignKeyConstraint(["financing_id"], ["financings.id"], name="fk_financing_entries_financing_id_financings", ondelete="CASCADE"),
        sa.UniqueConstraint("financing_id", "key", name="uq_financing_entries_financing_id_key"),
    )
    op.create_index("ix_financing_entries_financing_id", "financing_entries", ["financing_id"])


def downgrade() -> None:
    op.drop_table("financing_entries")
    op.drop_table("financings")
    op.drop_table("recurring_bills")
