"""Reserva compartilhada: cada movimentação tem um dono (a parte de cada pessoa)

Revision ID: 0013_reserve_holders
Revises: 0012_reserve_snapshots
Create Date: 2026-11-22
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013_reserve_holders"
down_revision: str | None = "0012_reserve_snapshots"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("reserve_movements", sa.Column("holder_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_reserve_movements_holder_id_users", "reserve_movements", "users", ["holder_id"], ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_reserve_movements_holder_id", "reserve_movements", ["holder_id"])
    op.execute("UPDATE reserve_movements SET holder_id = created_by")


def downgrade() -> None:
    op.drop_index("ix_reserve_movements_holder_id", "reserve_movements")
    op.drop_constraint("fk_reserve_movements_holder_id_users", "reserve_movements", type_="foreignkey")
    op.drop_column("reserve_movements", "holder_id")
