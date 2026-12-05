"""tipo de lançamento "investment" (aplicação, resgate, rebalanceamento)

O tipo é texto livre na coluna ``kind``; aqui só entra a ação do investimento.
Lançamentos antigos ficam como estão (aplicações importadas antes seguem como transferência).

Revision ID: 0034_investment_kind
Revises: 0033_account_shares
"""

import sqlalchemy as sa
from alembic import op

revision = "0034_investment_kind"
down_revision = "0033_account_shares"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("transactions", sa.Column("investment_action", sa.String(12)))


def downgrade() -> None:
    op.execute("UPDATE transactions SET kind = 'transfer' WHERE kind = 'investment'")
    op.drop_column("transactions", "investment_action")
