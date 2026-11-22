"""Registro central dos models (usado pelo Alembic e pelos testes).

Ao criar um módulo novo com tabelas, importe os models aqui.
"""

from app.core.db import Base
from app.modules.accounts.models import FinancialAccount
from app.modules.auth.models import RefreshToken, User
from app.modules.categories.models import Category
from app.modules.categorization.models import CategorizationFeedback, CategorizationRule
from app.modules.imports.models import ImportBatch
from app.modules.salary.models import SalaryPromise
from app.modules.transactions.models import Transaction
from app.modules.workspaces.models import Workspace, WorkspaceInvite, WorkspaceMember

__all__ = [
    "Base",
    "CategorizationFeedback",
    "CategorizationRule",
    "Category",
    "FinancialAccount",
    "ImportBatch",
    "RefreshToken",
    "SalaryPromise",
    "Transaction",
    "User",
    "Workspace",
    "WorkspaceInvite",
    "WorkspaceMember",
]
