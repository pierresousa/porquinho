"""Divisão de despesas (estilo Splitwise)

Revision ID: 0014_splits
Revises: 0013_reserve_holders
Create Date: 2026-11-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014_splits"
down_revision: str | None = "0013_reserve_holders"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _ts() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def _fk(table: str, col: str, ref: str, ondelete: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint([col], [f"{ref}.id"], name=f"fk_{table}_{col}_{ref}", ondelete=ondelete)


def upgrade() -> None:
    op.create_table(
        "split_groups",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("status", sa.String(10), server_default="open", nullable=False),
        *_ts(),
        sa.PrimaryKeyConstraint("id", name="pk_split_groups"),
        _fk("split_groups", "workspace_id", "workspaces", "CASCADE"),
        _fk("split_groups", "created_by", "users", "SET NULL"),
    )
    op.create_index("ix_split_groups_workspace_id", "split_groups", ["workspace_id"])

    op.create_table(
        "split_participants",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("split_group_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("display_name", sa.String(120), nullable=False),
        sa.Column("weight", sa.SmallInteger(), nullable=False),
        sa.Column("household_workspace_id", sa.Uuid(), nullable=True),
        sa.Column("members", sa.JSON(), nullable=True),
        sa.Column("joined_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_split_participants"),
        _fk("split_participants", "split_group_id", "split_groups", "CASCADE"),
        _fk("split_participants", "user_id", "users", "SET NULL"),
        _fk("split_participants", "household_workspace_id", "workspaces", "SET NULL"),
        sa.UniqueConstraint("split_group_id", "user_id", name="uq_split_participants_group_user"),
    )
    op.create_index("ix_split_participants_split_group_id", "split_participants", ["split_group_id"])

    op.create_table(
        "split_expenses",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("split_group_id", sa.Uuid(), nullable=False),
        sa.Column("paid_by", sa.Uuid(), nullable=False),
        sa.Column("description", sa.String(120), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("among", sa.JSON(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        *_ts(),
        sa.PrimaryKeyConstraint("id", name="pk_split_expenses"),
        _fk("split_expenses", "split_group_id", "split_groups", "CASCADE"),
        sa.ForeignKeyConstraint(["paid_by"], ["split_participants.id"], name="fk_split_expenses_paid_by_split_participants",
                                ondelete="CASCADE"),
        _fk("split_expenses", "created_by", "users", "SET NULL"),
    )
    op.create_index("ix_split_expenses_split_group_id", "split_expenses", ["split_group_id"])

    op.create_table(
        "split_payments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("split_group_id", sa.Uuid(), nullable=False),
        sa.Column("from_participant", sa.Uuid(), nullable=False),
        sa.Column("to_participant", sa.Uuid(), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        *_ts(),
        sa.PrimaryKeyConstraint("id", name="pk_split_payments"),
        _fk("split_payments", "split_group_id", "split_groups", "CASCADE"),
        sa.ForeignKeyConstraint(["from_participant"], ["split_participants.id"],
                                name="fk_split_payments_from_participant_split_participants", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["to_participant"], ["split_participants.id"],
                                name="fk_split_payments_to_participant_split_participants", ondelete="CASCADE"),
        _fk("split_payments", "created_by", "users", "SET NULL"),
    )
    op.create_index("ix_split_payments_split_group_id", "split_payments", ["split_group_id"])

    op.create_table(
        "split_invites",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("split_group_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("invited_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_split_invites"),
        _fk("split_invites", "split_group_id", "split_groups", "CASCADE"),
        _fk("split_invites", "invited_by", "users", "SET NULL"),
        sa.UniqueConstraint("token_hash", name="uq_split_invites_token_hash"),
    )
    op.create_index("ix_split_invites_split_group_id", "split_invites", ["split_group_id"])


def downgrade() -> None:
    for table in ("split_invites", "split_payments", "split_expenses", "split_participants", "split_groups"):
        op.drop_table(table)
