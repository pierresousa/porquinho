"""Notificações no aparelho e despesas de divisão ligadas ao extrato

Revision ID: 0023_push_split_link
Revises: 0022_net_worth
Create Date: 2026-11-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0023_push_split_link"
down_revision: str | None = "0022_net_worth"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "push_subscriptions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("endpoint", sa.Text(), nullable=False),
        sa.Column("p256dh", sa.String(200), nullable=False),
        sa.Column("auth", sa.String(100), nullable=False),
        sa.Column("user_agent", sa.String(300), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_push_subscriptions"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_push_subscriptions_user_id_users", ondelete="CASCADE"),
        sa.UniqueConstraint("endpoint", name="uq_push_subscriptions_endpoint"),
    )
    op.create_index("ix_push_subscriptions_user_id", "push_subscriptions", ["user_id"])
    op.create_table(
        "app_secrets",
        sa.Column("key", sa.String(60), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("key", name="pk_app_secrets"),
    )
    op.add_column("split_expenses", sa.Column("transaction_id", sa.Uuid(), nullable=True))
    op.create_foreign_key("fk_split_expenses_transaction_id_transactions", "split_expenses", "transactions",
                          ["transaction_id"], ["id"], ondelete="SET NULL")


def downgrade() -> None:
    op.drop_constraint("fk_split_expenses_transaction_id_transactions", "split_expenses", type_="foreignkey")
    op.drop_column("split_expenses", "transaction_id")
    op.drop_table("app_secrets")
    op.drop_table("push_subscriptions")
