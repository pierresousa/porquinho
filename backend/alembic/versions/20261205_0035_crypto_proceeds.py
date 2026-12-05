"""cripto: valor recebido informado numa venda

Revision ID: 0035_crypto_proceeds
Revises: 0034_investment_kind
"""

import sqlalchemy as sa
from alembic import op

revision = "0035_crypto_proceeds"
down_revision = "0034_investment_kind"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("crypto_movements", sa.Column("proceeds_brl", sa.Numeric(18, 2)))


def downgrade() -> None:
    op.drop_column("crypto_movements", "proceeds_brl")
