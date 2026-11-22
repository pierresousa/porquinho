"""Fase 9: carteiras cripto, movimentações e cotações

Revision ID: 0008_crypto
Revises: 0007_investments
Create Date: 2026-11-22
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008_crypto"
down_revision: str | None = "0007_investments"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

QTY = sa.Numeric(38, 18)
PRICE = sa.Numeric(24, 8)


def upgrade() -> None:
    op.create_table(
        "crypto_wallets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("chain", sa.String(20), nullable=False),
        sa.Column("address", sa.String(100), nullable=False),
        sa.Column("label", sa.String(60), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sync_error", sa.String(300), nullable=True),
        sa.Column("sync_cursor", sa.String(100), nullable=True),
        sa.Column("reported_native_balance", QTY, nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_crypto_wallets"),
        sa.UniqueConstraint("workspace_id", "chain", "address", name="uq_crypto_wallets_address"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name="fk_crypto_wallets_workspace_id_workspaces", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_crypto_wallets_created_by_users", ondelete="SET NULL"),
    )
    op.create_index("ix_crypto_wallets_workspace_id", "crypto_wallets", ["workspace_id"])

    op.create_table(
        "crypto_movements",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("wallet_id", sa.Uuid(), nullable=False),
        sa.Column("tx_hash", sa.String(100), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("asset", sa.String(30), nullable=False),
        sa.Column("contract", sa.String(100), nullable=True),
        sa.Column("price_symbol", sa.String(10), nullable=True),
        sa.Column("direction", sa.String(5), nullable=False),
        sa.Column("quantity", QTY, nullable=False),
        sa.Column("counterparty", sa.String(100), nullable=True),
        sa.Column("price_usd", PRICE, nullable=True),
        sa.Column("price_brl", PRICE, nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_crypto_movements"),
        sa.UniqueConstraint("wallet_id", "tx_hash", "asset", "position", "direction", name="uq_crypto_movements_identity"),
        sa.ForeignKeyConstraint(["wallet_id"], ["crypto_wallets.id"], name="fk_crypto_movements_wallet_id_crypto_wallets", ondelete="CASCADE"),
    )
    op.create_index("ix_crypto_movements_wallet_id", "crypto_movements", ["wallet_id"])
    op.create_index("ix_crypto_movements_occurred_at", "crypto_movements", ["occurred_at"])

    op.create_table(
        "market_prices",
        sa.Column("symbol", sa.String(10), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("close_usd", PRICE, nullable=False),
        sa.Column("high_usd", PRICE, nullable=True),
        sa.Column("low_usd", PRICE, nullable=True),
        sa.Column("source", sa.String(20), nullable=False),
        sa.PrimaryKeyConstraint("symbol", "day", name="pk_market_prices"),
    )
    op.create_table(
        "fx_rates",
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("usd_brl", sa.Numeric(12, 6), nullable=False),
        sa.PrimaryKeyConstraint("day", name="pk_fx_rates"),
    )


def downgrade() -> None:
    op.drop_table("fx_rates")
    op.drop_table("market_prices")
    op.drop_table("crypto_movements")
    op.drop_table("crypto_wallets")
