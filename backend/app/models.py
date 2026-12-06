"""Registro central dos models (usado pelo Alembic e pelos testes).

Ao criar um módulo novo com tabelas, importe os models aqui.
"""

from app.core.db import Base
from app.modules.accounts.models import AccountBalance, AccountShare, FinancialAccount
from app.modules.auth.models import PasswordResetToken, RefreshToken, User
from app.modules.categories.models import Category
from app.modules.categorization.models import CategorizationFeedback, CategorizationRule
from app.modules.crypto.models import CryptoMovement, CryptoPeriod, CryptoWallet, FxRate, MarketPrice
from app.modules.financing.models import FgtsHolder, Financing, FinancingEntry
from app.modules.imports.models import ImportBatch
from app.modules.goals.models import SavingsGoal
from app.modules.insights.models import CategoryBudget
from app.modules.investments.models import EmergencyReserve, ReserveMovement
from app.modules.planning.models import BillSuggestionDismissal, RecurringBill
from app.modules.push.models import AppSecret, PushSubscription
from app.modules.reminders.models import NotificationLog
from app.modules.salary.models import SalaryPromise
from app.modules.splits.models import SplitExpense, SplitGroup, SplitInvite, SplitParticipant, SplitPayment
from app.modules.stocks.models import StockIncome, StockQuote, StockTrade
from app.modules.transactions.models import Transaction
from app.modules.wealth.models import NetWorthSnapshot, WealthAsset
from app.modules.workspaces.models import Workspace, WorkspaceInvite, WorkspaceMember
from app.modules.envelopes.models import Envelope, EnvelopeCategory
from app.modules.viewcache.models import CachedView
from app.modules.ask.feedback import AskFeedback
from app.modules.openfinance.models import PluggyAccount, PluggyConnection, PluggyItem

__all__ = [
    "AskFeedback",
    "PluggyAccount",
    "PluggyConnection",
    "PluggyItem",
    "Envelope",
    "EnvelopeCategory",
    "CachedView",
    "AccountBalance",
    "AppSecret",
    "BillSuggestionDismissal",
    "CategoryBudget",
    "Base",
    "CategorizationFeedback",
    "CategorizationRule",
    "Category",
    "CryptoMovement",
    "CryptoPeriod",
    "CryptoWallet",
    "EmergencyReserve",
    "AccountShare",
    "FinancialAccount",
    "FgtsHolder",
    "Financing",
    "FinancingEntry",
    "FxRate",
    "ImportBatch",
    "MarketPrice",
    "NetWorthSnapshot",
    "NotificationLog",
    "PushSubscription",
    "PasswordResetToken",
    "RecurringBill",
    "RefreshToken",
    "ReserveMovement",
    "SalaryPromise",
    "SavingsGoal",
    "SplitExpense",
    "SplitGroup",
    "SplitInvite",
    "SplitParticipant",
    "SplitPayment",
    "StockIncome",
    "StockQuote",
    "StockTrade",
    "Transaction",
    "User",
    "WealthAsset",
    "Workspace",
    "WorkspaceInvite",
    "WorkspaceMember",
]
