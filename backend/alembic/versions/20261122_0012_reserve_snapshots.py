"""Reserva: saldo informado vira "foto" (aportes anteriores à foto não somam de novo)

Revision ID: 0012_reserve_snapshots
Revises: 0011_google_password_reset
Create Date: 2026-11-22
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012_reserve_snapshots"
down_revision: str | None = "0011_google_password_reset"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("reserve_movements", sa.Column("snapshot_balance", sa.Numeric(14, 2), nullable=True))
    # Saldo informado = saldo acumulado até aquele lançamento (como era calculado antes).
    op.execute(
        """
        UPDATE reserve_movements AS m
        SET snapshot_balance = s.running
        FROM (
            SELECT id, SUM(amount) OVER (
                PARTITION BY workspace_id ORDER BY date, created_at, id ROWS UNBOUNDED PRECEDING
            ) AS running
            FROM reserve_movements
        ) AS s
        WHERE m.id = s.id AND m.kind IN ('opening', 'yield')
        """
    )


def downgrade() -> None:
    op.drop_column("reserve_movements", "snapshot_balance")
