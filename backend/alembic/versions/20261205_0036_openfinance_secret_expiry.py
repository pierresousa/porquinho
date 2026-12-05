"""open finance: validade do Client Secret (para avisar antes de vencer)

Conexões já salvas ganham uma data estimada: 180 dias a partir de quando foram criadas.

Revision ID: 0036_of_secret_expiry
Revises: 0035_crypto_proceeds
"""

import sqlalchemy as sa
from alembic import op

revision = "0036_of_secret_expiry"
down_revision = "0035_crypto_proceeds"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("pluggy_connections", sa.Column("secret_expires_on", sa.Date()))
    op.add_column("pluggy_connections", sa.Column("secret_expiry_estimated", sa.Boolean(), nullable=False,
                                                  server_default=sa.true()))
    op.execute("UPDATE pluggy_connections SET secret_expires_on = (created_at + interval '180 days')::date")


def downgrade() -> None:
    op.drop_column("pluggy_connections", "secret_expiry_estimated")
    op.drop_column("pluggy_connections", "secret_expires_on")
