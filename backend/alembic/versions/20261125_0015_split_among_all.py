"""Despesas "entre todos" passam a incluir quem entra depois

Revision ID: 0015_split_among_all
Revises: 0014_splits
Create Date: 2026-11-25

Até aqui, "todos" era gravado como a lista de partes do momento do lançamento. Agora lista
vazia significa "todos". Converte as despesas cuja lista era exatamente as partes que já
estavam na divisão quando a despesa foi lançada.
"""

import json
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015_split_among_all"
down_revision: str | None = "0014_splits"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    participants: dict[str, list[tuple]] = {}
    for row in bind.execute(sa.text("SELECT id, split_group_id, joined_at FROM split_participants")):
        participants.setdefault(str(row.split_group_id), []).append((str(row.id), row.joined_at))
    expenses = bind.execute(sa.text("SELECT id, split_group_id, among, created_at FROM split_expenses")).fetchall()
    for e in expenses:
        among = e.among if isinstance(e.among, list) else json.loads(e.among or "[]")
        if not among:
            continue
        present = {pid for pid, joined in participants.get(str(e.split_group_id), []) if joined <= e.created_at}
        if {str(x) for x in among} == present:
            bind.execute(
                sa.text("UPDATE split_expenses SET among = CAST(:among AS json) WHERE id = :id"),
                {"among": "[]", "id": e.id},
            )


def downgrade() -> None:
    pass  # sem volta: a lista de partes de cada momento não é guardada
