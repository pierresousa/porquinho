"""caixinhas (fundos para gastos previstos)

Revision ID: 0031_envelopes
Revises: 0030_goals_reserve
"""

import sqlalchemy as sa
from alembic import op

revision = "0031_envelopes"
down_revision = "0030_goals_reserve"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "envelopes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("workspace_id", sa.Uuid(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("name", sa.String(60), nullable=False),
        sa.Column("icon", sa.String(16)),
        sa.Column("target_amount", sa.Numeric(14, 2)),
        sa.Column("monthly_amount", sa.Numeric(14, 2)),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("archived_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_envelopes_workspace_id", "envelopes", ["workspace_id"])
    op.create_table(
        "envelope_categories",
        sa.Column("envelope_id", sa.Uuid(), sa.ForeignKey("envelopes.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("category_id", sa.Uuid(), sa.ForeignKey("categories.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("workspace_id", sa.Uuid(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.UniqueConstraint("workspace_id", "category_id", name="uq_envelope_category_ws"),
    )
    op.add_column("transactions", sa.Column("envelope_id", sa.Uuid(), nullable=True))
    op.create_foreign_key("fk_transactions_envelope", "transactions", "envelopes", ["envelope_id"], ["id"],
                          ondelete="SET NULL")
    op.create_index("ix_transactions_envelope_id", "transactions", ["envelope_id"])
    op.add_column("transactions", sa.Column("envelope_locked", sa.Boolean(), nullable=False,
                                            server_default=sa.false()))


def downgrade() -> None:
    op.execute("UPDATE transactions SET kind = 'expense' WHERE kind = 'fund'")
    op.drop_column("transactions", "envelope_locked")
    op.drop_index("ix_transactions_envelope_id", table_name="transactions")
    op.drop_constraint("fk_transactions_envelope", "transactions", type_="foreignkey")
    op.drop_column("transactions", "envelope_id")
    op.drop_table("envelope_categories")
    op.drop_index("ix_envelopes_workspace_id", table_name="envelopes")
    op.drop_table("envelopes")
