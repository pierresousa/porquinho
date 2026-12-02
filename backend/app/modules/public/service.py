"""Números públicos da página inicial (só totais, nada que identifique alguém)."""

import datetime as dt
import time

from sqlalchemy import func, select, union_all
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import User
from app.modules.crypto.models import CryptoWallet
from app.modules.goals.models import SavingsGoal
from app.modules.imports.models import ImportBatch
from app.modules.investments.models import ReserveMovement
from app.modules.splits.models import SplitExpense
from app.modules.stocks.models import StockIncome, StockTrade
from app.modules.transactions.models import Transaction

ACTIVE_DAYS = 30
TTL_SECONDS = 3600
_cache: dict[str, tuple[float, int]] = {}


async def count_active_users(session: AsyncSession, now: dt.datetime | None = None) -> int:
    """Pessoas que fizeram algo de verdade nos últimos 30 dias: importaram extrato, criaram ou
    editaram lançamento, mexeram em reserva, objetivos, investimentos, cripto ou divisões.
    Abrir o app (ou a sessão se renovar sozinha) não conta."""
    since = (now or dt.datetime.now(dt.UTC)) - dt.timedelta(days=ACTIVE_DAYS)
    actions = union_all(
        select(Transaction.created_by.label("uid")).where(Transaction.created_by.is_not(None),
                                                          Transaction.updated_at >= since),
        select(ImportBatch.created_by).where(ImportBatch.created_at >= since),
        select(ReserveMovement.created_by).where(ReserveMovement.created_at >= since),
        select(SavingsGoal.created_by).where(SavingsGoal.created_at >= since),
        select(StockTrade.created_by).where(StockTrade.updated_at >= since),
        select(StockIncome.created_by).where(StockIncome.updated_at >= since),
        select(CryptoWallet.created_by).where(CryptoWallet.created_at >= since),
        select(SplitExpense.created_by).where(SplitExpense.updated_at >= since),
    ).subquery()
    return await session.scalar(
        select(func.count(func.distinct(actions.c.uid))).join(User, User.id == actions.c.uid)
    ) or 0


async def active_users(session: AsyncSession) -> int:
    """Guardado por 1 hora: a página inicial pode ser aberta muitas vezes sem pesar no banco."""
    cached = _cache.get("active")
    if cached and time.monotonic() - cached[0] < TTL_SECONDS:
        return cached[1]
    value = await count_active_users(session)
    _cache["active"] = (time.monotonic(), value)
    return value
