"""cartão: limite e vencimento; cripto: saída que não foi venda

Revision ID: 0027_cards_crypto_tax
Revises: 0026_account_balances
"""

import sqlalchemy as sa
from alembic import op

revision = "0027_cards_crypto_tax"
down_revision = "0026_account_balances"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("financial_accounts", sa.Column("card_limit", sa.Numeric(14, 2)))
    op.add_column("financial_accounts", sa.Column("card_due_day", sa.SmallInteger()))
    op.add_column("crypto_movements", sa.Column("not_sale", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    op.drop_column("crypto_movements", "not_sale")
    op.drop_column("financial_accounts", "card_due_day")
    op.drop_column("financial_accounts", "card_limit")
