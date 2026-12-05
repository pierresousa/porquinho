"""Exportação dos dados do espaço ativo (backup pessoal / planilha)."""

import csv
import datetime as dt
import io
import uuid
from decimal import Decimal

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.accounts.visibility import account_filter, in_scope
from app.modules.accounts.models import FinancialAccount
from app.modules.auth.models import User
from app.modules.categories.models import Category
from app.modules.categorization.models import CategorizationRule
from app.modules.crypto.models import CryptoWallet
from app.modules.investments.models import EmergencyReserve, ReserveMovement
from app.modules.salary.models import SalaryPromise
from app.modules.transactions.models import Transaction
from app.modules.workspaces.models import Workspace

KIND_PT = {
    "income": "Ganho",
    "expense": "Despesa",
    "refund": "Estorno",
    "transfer": "Transferência",
    "card_payment": "Pagamento de fatura",
    "fund": "Pago pela caixinha",
    "investment": "Investimento",
}


def _br_number(value: Decimal) -> str:
    return f"{value:.2f}".replace(".", ",")


async def _transactions(session: AsyncSession, workspace_id: uuid.UUID, date_from=None, date_to=None):
    stmt = (
        select(Transaction, FinancialAccount.name, Category.name, User.name)
        .join(FinancialAccount, FinancialAccount.id == Transaction.account_id)
        .outerjoin(Category, Category.id == Transaction.category_id)
        .outerjoin(User, User.id == Transaction.created_by)
        .where(in_scope(workspace_id), Transaction.deleted_at.is_(None))
        .order_by(Transaction.date, Transaction.created_at)
    )
    if date_from:
        stmt = stmt.where(Transaction.date >= date_from)
    if date_to:
        stmt = stmt.where(Transaction.date <= date_to)
    return list((await session.execute(stmt)).all())


async def transactions_csv(
    session: AsyncSession, workspace_id: uuid.UUID, date_from: dt.date | None, date_to: dt.date | None
) -> str:
    """CSV no padrão do Excel em português: ';' como separador e vírgula decimal."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    writer.writerow(["Data", "Descrição", "Valor", "Tipo", "Categoria", "Conta", "Parcela", "Observações", "Lançado por"])
    for tx, account, category, author in await _transactions(session, workspace_id, date_from, date_to):
        parcel = f"{tx.installment_no}/{tx.installment_total}" if tx.installment_no else ""
        writer.writerow([
            tx.date.strftime("%d/%m/%Y"), tx.description, _br_number(tx.amount), KIND_PT.get(tx.kind, tx.kind),
            category or "", account, parcel, tx.notes or "", author or "",
        ])
    return "﻿" + buffer.getvalue()  # BOM: o Excel reconhece os acentos


def _row(obj, fields: list[str]) -> dict:
    out = {}
    for field in fields:
        value = getattr(obj, field)
        if isinstance(value, (Decimal, uuid.UUID)):
            value = str(value)
        elif isinstance(value, (dt.date, dt.datetime)):
            value = value.isoformat()
        out[field] = value
    return out


async def backup(session: AsyncSession, workspace: Workspace) -> dict:
    ws_id = workspace.id
    accounts = await session.scalars(select(FinancialAccount).where(account_filter(ws_id)))
    categories = await session.scalars(select(Category).where(Category.workspace_id == ws_id))
    rules = await session.scalars(select(CategorizationRule).where(CategorizationRule.workspace_id == ws_id))
    promises = await session.scalars(select(SalaryPromise).where(SalaryPromise.workspace_id == ws_id))
    reserve = await session.get(EmergencyReserve, ws_id)
    movements = await session.scalars(select(ReserveMovement).where(ReserveMovement.workspace_id == ws_id))
    wallets = await session.scalars(select(CryptoWallet).where(CryptoWallet.workspace_id == ws_id))
    used_categories = await session.scalars(
        select(Category).where(or_(Category.workspace_id == ws_id, Category.workspace_id.is_(None),
                                   Category.id.in_(select(Transaction.category_id).where(in_scope(ws_id)))))
    )
    names = {c.id: c.name for c in used_categories}

    return {
        "format": "porquinho-backup",
        "version": 1,
        "exported_at": dt.datetime.now(dt.UTC).isoformat(),
        "workspace": {"name": workspace.name, "type": str(workspace.type), "savings_goal_pct": str(workspace.savings_goal_pct) if workspace.savings_goal_pct is not None else None},
        "accounts": [_row(a, ["id", "name", "type", "institution", "archived_at"]) for a in accounts],
        "custom_categories": [_row(c, ["id", "kind", "name", "icon", "color", "archived_at"]) for c in categories],
        "transactions": [
            {
                **_row(tx, ["id", "date", "description", "amount", "kind", "installment_no", "installment_total", "notes", "categorization_source"]),
                "account": account,
                "category": category,
                "created_by": author,
            }
            for tx, account, category, author in await _transactions(session, ws_id)
        ],
        "categorization_rules": [
            {**_row(r, ["match_type", "category_kind", "pattern", "confirmations", "corrections"]), "category": names.get(r.category_id)}
            for r in rules
        ],
        "salary_promises": [_row(p, ["description", "amount", "day_of_month", "start_month", "end_month", "is_active"]) for p in promises],
        "emergency_reserve": {
            "settings": _row(reserve, ["target_months", "target_amount_override"]) if reserve else None,
            "movements": [_row(m, ["date", "amount", "note"]) for m in movements],
        },
        "crypto_wallets": [_row(w, ["chain", "address", "label"]) for w in wallets],
    }
