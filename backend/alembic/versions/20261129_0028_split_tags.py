"""lançamentos: dividir em categorias e etiquetas

Revision ID: 0028_split_tags
Revises: 0027_cards_crypto_tax
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0028_split_tags"
down_revision = "0027_cards_crypto_tax"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("transactions", sa.Column("split_parent_id", sa.Uuid(), nullable=True))
    op.create_foreign_key("fk_transactions_split_parent", "transactions", "transactions", ["split_parent_id"], ["id"],
                          ondelete="CASCADE")
    op.create_index("ix_transactions_split_parent_id", "transactions", ["split_parent_id"])
    op.add_column("transactions", sa.Column("tags", postgresql.ARRAY(sa.String(40)), nullable=False,
                                            server_default=sa.text("'{}'")))
    op.create_index("ix_transactions_tags", "transactions", ["tags"], postgresql_using="gin")


def downgrade() -> None:
    op.drop_index("ix_transactions_tags", table_name="transactions")
    op.drop_column("transactions", "tags")
    op.drop_index("ix_transactions_split_parent_id", table_name="transactions")
    op.drop_constraint("fk_transactions_split_parent", "transactions", type_="foreignkey")
    op.drop_column("transactions", "split_parent_id")
