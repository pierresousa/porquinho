"""caixinhas: data para chegar no alvo

Revision ID: 0037_envelope_target_date
Revises: 0036_of_secret_expiry
"""

import sqlalchemy as sa
from alembic import op

revision = "0037_envelope_target_date"
down_revision = "0036_of_secret_expiry"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("envelopes", sa.Column("target_date", sa.Date()))


def downgrade() -> None:
    op.drop_column("envelopes", "target_date")
