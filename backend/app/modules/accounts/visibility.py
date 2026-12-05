"""Quais contas cada espaço enxerga.

Uma conta mora num espaço (``workspace_id``), mas pode aparecer em outros:

- **No Pessoal do titular:** contas de grupos que têm a pessoa como titular (``owner_id``),
  enquanto ela for membro do grupo. Conta conjunta aparece só no Pessoal do titular.
- **Em grupos escolhidos:** o titular compartilha a conta (``account_shares``).

É a mesma conta, com os mesmos lançamentos: nada é copiado. Toda consulta de lançamentos de
um espaço usa ``in_scope(ws)`` no lugar de ``Transaction.workspace_id == ws``.
"""

import uuid

from sqlalchemy import Select, and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.accounts.models import AccountShare, FinancialAccount
from app.modules.workspaces.models import Workspace, WorkspaceMember, WorkspaceType


def _personal_owner(workspace_id: uuid.UUID):
    """Dono do espaço, se ele for um Pessoal (senão, nulo)."""
    return (select(Workspace.owner_id)
            .where(Workspace.id == workspace_id, Workspace.type == WorkspaceType.personal)
            .scalar_subquery())


def account_filter(workspace_id: uuid.UUID):
    """Condição (sobre ``FinancialAccount``) das contas visíveis no espaço."""
    owner = _personal_owner(workspace_id)
    my_groups = select(WorkspaceMember.workspace_id).where(WorkspaceMember.user_id == owner)
    shared_here = select(AccountShare.account_id).where(AccountShare.workspace_id == workspace_id)
    return or_(
        FinancialAccount.workspace_id == workspace_id,
        FinancialAccount.id.in_(shared_here),
        and_(FinancialAccount.owner_id == owner, FinancialAccount.workspace_id.in_(my_groups),
             FinancialAccount.type != "envelope"),
    )


def visible_accounts(workspace_id: uuid.UUID) -> Select:
    """``select(FinancialAccount.id)`` das contas visíveis no espaço (para usar em ``in_``)."""
    return select(FinancialAccount.id).where(account_filter(workspace_id))


def in_scope(workspace_id: uuid.UUID, column=None):
    """Condição para lançamentos do espaço: ``Transaction.account_id`` numa conta visível."""
    if column is None:
        from app.modules.transactions.models import Transaction

        column = Transaction.account_id
    return column.in_(visible_accounts(workspace_id))


async def is_visible(session: AsyncSession, workspace_id: uuid.UUID, account_id: uuid.UUID) -> bool:
    found = await session.scalar(
        select(FinancialAccount.id).where(FinancialAccount.id == account_id, account_filter(workspace_id)))
    return found is not None


async def linked_workspaces(session: AsyncSession, workspace_id: uuid.UUID) -> set[uuid.UUID]:
    """Espaços cujos números mudam quando algo muda neste (para limpar os cálculos guardados)."""
    ws = await session.get(Workspace, workspace_id)
    if ws is None:
        return set()
    if ws.type == WorkspaceType.personal:
        # Grupos onde a pessoa está (contas dela aparecem lá) .
        rows = await session.scalars(select(WorkspaceMember.workspace_id).where(
            WorkspaceMember.user_id == ws.owner_id))
        return set(rows) - {workspace_id}
    # Grupo: o Pessoal de cada membro e os grupos com contas compartilhadas daqui.
    members = select(WorkspaceMember.user_id).where(WorkspaceMember.workspace_id == workspace_id)
    personal = await session.scalars(select(Workspace.id).where(Workspace.type == WorkspaceType.personal,
                                                                Workspace.owner_id.in_(members)))
    shared = await session.scalars(select(AccountShare.workspace_id).join(
        FinancialAccount, FinancialAccount.id == AccountShare.account_id).where(
        FinancialAccount.workspace_id == workspace_id))
    return (set(personal) | set(shared)) - {workspace_id}
