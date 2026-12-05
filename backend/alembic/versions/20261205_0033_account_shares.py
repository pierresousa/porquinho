"""contas que aparecem em outros grupos (account_shares)

Nenhum dado é movido: as contas continuam onde moram. Contas de grupos passam a aparecer
também no Pessoal do titular pela regra de visibilidade (app/modules/accounts/visibility.py).

Revision ID: 0033_account_shares
Revises: 0032_openfinance
"""

import sqlalchemy as sa
from alembic import op

revision = "0033_account_shares"
down_revision = "0032_openfinance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "account_shares",
        sa.Column("account_id", sa.Uuid(), sa.ForeignKey("financial_accounts.id", ondelete="CASCADE"),
                  primary_key=True),
        sa.Column("workspace_id", sa.Uuid(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_account_shares_workspace_id", "account_shares", ["workspace_id"])
    op.create_index("ix_financial_accounts_owner_id", "financial_accounts", ["owner_id"])


def downgrade() -> None:
    op.drop_index("ix_financial_accounts_owner_id", table_name="financial_accounts")
    op.drop_table("account_shares")
