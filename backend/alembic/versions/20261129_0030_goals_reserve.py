"""objetivos guardados na reserva

Revision ID: 0030_goals_reserve
Revises: 0029_cached_views
"""

import sqlalchemy as sa
from alembic import op

revision = "0030_goals_reserve"
down_revision = "0029_cached_views"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("savings_goals", sa.Column("in_reserve", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("reserve_movements", sa.Column("goal_id", sa.Uuid(), nullable=True))
    op.create_foreign_key("fk_reserve_movements_goal", "reserve_movements", "savings_goals", ["goal_id"], ["id"],
                          ondelete="SET NULL")
    op.create_index("ix_reserve_movements_goal_id", "reserve_movements", ["goal_id"])


def downgrade() -> None:
    op.drop_index("ix_reserve_movements_goal_id", table_name="reserve_movements")
    op.drop_constraint("fk_reserve_movements_goal", "reserve_movements", type_="foreignkey")
    op.drop_column("reserve_movements", "goal_id")
    op.drop_column("savings_goals", "in_reserve")
