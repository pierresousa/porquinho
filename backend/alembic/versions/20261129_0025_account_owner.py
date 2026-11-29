"""Titular da conta

Revision ID: 0025_account_owner
Revises: 0024_goods_fgts
Create Date: 2026-11-29

Contas existentes: o titular passa a ser quem mais importou/lançou nelas (em grupos, quem
cadastrou a conta nem sempre é o dono); sem lançamentos, quem cadastrou.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0025_account_owner"
down_revision: str | None = "0024_goods_fgts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("financial_accounts", sa.Column("owner_id", sa.Uuid(), nullable=True))
    op.create_foreign_key("fk_financial_accounts_owner_id_users", "financial_accounts", "users",
                          ["owner_id"], ["id"], ondelete="SET NULL")
    op.execute(
        """
        UPDATE financial_accounts a SET owner_id = COALESCE(
            (SELECT t.created_by FROM transactions t
              WHERE t.account_id = a.id AND t.created_by IS NOT NULL AND t.deleted_at IS NULL
              GROUP BY t.created_by ORDER BY count(*) DESC LIMIT 1),
            a.created_by)
        """
    )


def downgrade() -> None:
    op.drop_constraint("fk_financial_accounts_owner_id_users", "financial_accounts", type_="foreignkey")
    op.drop_column("financial_accounts", "owner_id")
