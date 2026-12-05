"""open finance (Meu Pluggy): credencial cifrada por pessoa, conexões e vínculo de contas

Revision ID: 0032_openfinance
Revises: 0031_envelopes
"""

import sqlalchemy as sa
from alembic import op

revision = "0032_openfinance"
down_revision = "0031_envelopes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "pluggy_connections",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("workspace_id", sa.Uuid(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("credentials", sa.Text(), nullable=False),
        sa.Column("client_id_hint", sa.String(8), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="ok"),
        sa.Column("last_error", sa.String(300)),
        sa.Column("last_sync_at", sa.DateTime(timezone=True)),
        sa.Column("last_sync_day", sa.Date()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("workspace_id", "user_id", name="uq_pluggy_connection_ws_user"),
    )
    op.create_index("ix_pluggy_connections_workspace_id", "pluggy_connections", ["workspace_id"])
    op.create_index("ix_pluggy_connections_user_id", "pluggy_connections", ["user_id"])
    op.create_table(
        "pluggy_items",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("connection_id", sa.Uuid(), sa.ForeignKey("pluggy_connections.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("item_id", sa.String(64), nullable=False),
        sa.Column("connector_name", sa.String(80)),
        sa.Column("status", sa.String(40)),
        sa.Column("consent_expires_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("connection_id", "item_id", name="uq_pluggy_item_connection"),
    )
    op.create_index("ix_pluggy_items_connection_id", "pluggy_items", ["connection_id"])
    op.create_table(
        "pluggy_accounts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("connection_id", sa.Uuid(), sa.ForeignKey("pluggy_connections.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("item_id", sa.String(64), nullable=False),
        sa.Column("pluggy_account_id", sa.String(64), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("type", sa.String(10), nullable=False),
        sa.Column("subtype", sa.String(30)),
        sa.Column("number_hint", sa.String(4)),
        sa.Column("account_id", sa.Uuid(), sa.ForeignKey("financial_accounts.id", ondelete="SET NULL")),
        sa.Column("ignored", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("synced_until", sa.Date()),
        sa.Column("last_imported", sa.Integer()),
        sa.UniqueConstraint("connection_id", "pluggy_account_id", name="uq_pluggy_account_connection"),
    )
    op.create_index("ix_pluggy_accounts_connection_id", "pluggy_accounts", ["connection_id"])
    op.create_index("ix_transactions_account_external_id", "transactions", ["account_id", "external_id"],
                    postgresql_where=sa.text("external_id IS NOT NULL"))


def downgrade() -> None:
    op.drop_index("ix_transactions_account_external_id", table_name="transactions")
    op.drop_table("pluggy_accounts")
    op.drop_table("pluggy_items")
    op.drop_table("pluggy_connections")
