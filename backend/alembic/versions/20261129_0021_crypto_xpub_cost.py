"""Cripto: xpub como endereço e custo real informado nas entradas

Revision ID: 0021_crypto_xpub_cost
Revises: 0020_savings_goals
Create Date: 2026-11-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0021_crypto_xpub_cost"
down_revision: str | None = "0020_savings_goals"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("crypto_wallets", "address", type_=sa.String(120), existing_type=sa.String(100))
    op.add_column("crypto_movements", sa.Column("cost_brl", sa.Numeric(18, 2), nullable=True))
    op.add_column("crypto_movements", sa.Column("cost_usd", sa.Numeric(18, 2), nullable=True))


def downgrade() -> None:
    op.drop_column("crypto_movements", "cost_usd")
    op.drop_column("crypto_movements", "cost_brl")
    op.alter_column("crypto_wallets", "address", type_=sa.String(100), existing_type=sa.String(120))
