import datetime as dt
import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.accounts.service import get_account
from app.modules.accounts.visibility import in_scope
from app.modules.categorization import installments
from app.modules.categorization import service as categorization
from app.modules.categories.service import get_visible_category
from app.modules.envelopes import service as envelopes
from app.modules.transactions.models import Transaction
from app.modules.transactions.schemas import (
    CategoryRef,
    Ref,
    Totals,
    TransactionIn,
    TransactionOut,
    SplitIn,
    SplitOut,
    SplitPartOut,
    TagSummary,
    TransactionUpdate,
    check_consistency,
    investment_action,
)
from app.shared.errors import InvalidInput, NotFound

ZERO = Decimal("0.00")


@dataclass(frozen=True)
class TransactionFilters:
    date_from: dt.date | None = None
    date_to: dt.date | None = None
    account_id: uuid.UUID | None = None
    category_id: uuid.UUID | None = None
    kind: str | None = None
    q: str | None = None
    uncategorized: bool = False
    tag: str | None = None


def to_out(t: Transaction) -> TransactionOut:
    return TransactionOut(
        id=t.id,
        date=t.date,
        description=t.description,
        amount=t.amount,
        kind=t.kind,
        investment_action=t.investment_action,
        account=Ref(id=t.account.id, name=t.account.name),
        category=(
            CategoryRef(
                id=t.category.id, name=t.category.name, icon=t.category.icon, color=t.category.color
            )
            if t.category
            else None
        ),
        notes=t.notes,
        installment_no=t.installment_no,
        installment_total=t.installment_total,
        tags=list(t.tags or []),
        split_parent_id=t.split_parent_id,
        envelope=Ref(id=t.envelope.id, name=t.envelope.name) if t.envelope_id and t.envelope else None,
        envelope_locked=t.envelope_locked,
        envelope_move=t.account.type == "envelope",
        categorization_source=t.categorization_source,
        created_by=Ref(id=t.creator.id, name=t.creator.name) if t.creator else None,
        created_at=t.created_at,
    )


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _conditions(workspace_id: uuid.UUID, f: TransactionFilters) -> list:
    # Lançamentos das contas visíveis no espaço (inclui contas que moram em outro e aparecem aqui).
    conds = [in_scope(workspace_id), Transaction.deleted_at.is_(None)]
    if f.date_from:
        conds.append(Transaction.date >= f.date_from)
    if f.date_to:
        conds.append(Transaction.date <= f.date_to)
    if f.account_id:
        conds.append(Transaction.account_id == f.account_id)
    if f.category_id:
        conds.append(Transaction.category_id == f.category_id)
    if f.kind:
        conds.append(Transaction.kind == f.kind)
    if f.q and f.q.strip():
        conds.append(Transaction.description.ilike(f"%{_escape_like(f.q.strip())}%", escape="\\"))
    if f.tag:
        conds.append(Transaction.tags.any(f.tag))
    if f.uncategorized:
        conds.append(Transaction.category_id.is_(None))
        conds.append(Transaction.kind.in_(["income", "expense", "refund"]))
    return conds


def _with_relations(stmt):
    return stmt.options(
        selectinload(Transaction.account),
        selectinload(Transaction.category),
        selectinload(Transaction.creator),
        selectinload(Transaction.envelope),
    )


async def list_transactions(
    session: AsyncSession,
    workspace_id: uuid.UUID,
    filters: TransactionFilters,
    limit: int,
    offset: int,
) -> tuple[list[Transaction], int, Totals]:
    conds = _conditions(workspace_id, filters)

    total = await session.scalar(select(func.count()).select_from(Transaction).where(*conds))

    income_sum = func.coalesce(
        func.sum(case((Transaction.kind == "income", Transaction.amount), else_=0)), 0
    )
    expense_sum = func.coalesce(
        func.sum(
            case((Transaction.kind.in_(["expense", "refund"]), -Transaction.amount), else_=0)
        ),
        0,
    )
    income, expense = (await session.execute(select(income_sum, expense_sum).where(*conds))).one()
    income = Decimal(income).quantize(ZERO)
    expense = Decimal(expense).quantize(ZERO)

    stmt = (
        _with_relations(select(Transaction).where(*conds))
        .order_by(Transaction.date.desc(), Transaction.created_at.desc(), Transaction.id)
        .limit(limit)
        .offset(offset)
    )
    items = list(await session.scalars(stmt))
    return items, int(total or 0), Totals(income=income, expense=expense, net=income - expense)


async def get_transaction(
    session: AsyncSession, workspace_id: uuid.UUID, transaction_id: uuid.UUID
) -> Transaction:
    stmt = _with_relations(
        select(Transaction).where(
            Transaction.id == transaction_id,
            in_scope(workspace_id),
            Transaction.deleted_at.is_(None),
        )
    ).execution_options(populate_existing=True)
    transaction = await session.scalar(stmt)
    if transaction is None:
        raise NotFound("Transação não encontrada.")
    return transaction


async def _validate_refs(
    session: AsyncSession,
    workspace_id: uuid.UUID,
    account_id: uuid.UUID,
    category_id: uuid.UUID | None,
    kind: str,
    require_active_account: bool,
):
    """Confere conta e categoria. Devolve a conta (o lançamento mora no espaço dela)."""
    account = await get_account(session, workspace_id, account_id)
    if require_active_account and account.archived_at is not None:
        raise InvalidInput("Esta conta está arquivada.")
    if category_id is not None:
        try:
            category = await get_visible_category(session, workspace_id, category_id)
        except NotFound:
            if account.workspace_id == workspace_id:
                raise
            # Conta de outro espaço: vale também uma categoria criada lá.
            category = await get_visible_category(session, account.workspace_id, category_id)
        expected = "income" if kind == "income" else "expense"
        if category.kind != expected:
            raise InvalidInput("A categoria não combina com o tipo do lançamento.")
    return account


async def create_transaction(
    session: AsyncSession, workspace_id: uuid.UUID, user_id: uuid.UUID, data: TransactionIn
) -> Transaction:
    account = await _validate_refs(
        session, workspace_id, data.account_id, data.category_id, data.kind, True
    )
    book = await categorization.load_book(session, workspace_id)
    suggestion = categorization.suggest(book, data.description, data.kind)

    transaction = Transaction(
        id=uuid.uuid4(),
        workspace_id=account.workspace_id,  # o lançamento mora onde a conta mora
        account_id=data.account_id,
        category_id=data.category_id,
        created_by=user_id,
        date=data.date,
        amount=data.amount,
        kind=data.kind,
        description=data.description,
        notes=data.notes or None,
        installment_no=data.installment_no,
        installment_total=data.installment_total,
        tags=data.tags,
        investment_action=investment_action(data.kind, data.amount, data.investment_action),
        categorization_source="manual" if data.category_id else "none",
    )
    session.add(transaction)
    await session.flush()  # a transação precisa existir antes do registro de feedback
    if data.category_id:
        categorization.learn(
            session,
            book,
            workspace_id=workspace_id,
            user_id=user_id,
            description=data.description,
            transaction_kind=data.kind,
            category_id=data.category_id,
            suggested_category_id=suggestion.category_id if suggestion else None,
            transaction_id=transaction.id,
        )
    await session.flush()
    if transaction.category_id is None:
        await installments.fill_uncategorized(session, transaction.account_id, [transaction])
        await session.flush()
    await envelopes.apply(session, transaction.workspace_id, [transaction])
    return await get_transaction(session, workspace_id, transaction.id)


async def update_transaction(
    session: AsyncSession,
    workspace_id: uuid.UUID,
    transaction: Transaction,
    data: TransactionUpdate,
    user_id: uuid.UUID | None = None,
) -> Transaction:
    changes = data.model_dump(exclude_unset=True)
    if changes.get("tags", []) is None:
        changes.pop("tags")
    # O formulário trata "pago pela caixinha" como despesa: editar não tira o gasto da caixinha.
    if transaction.kind == "fund" and changes.get("kind") == "expense":
        changes["kind"] = "fund"
    previous_category = transaction.category_id
    # Campos obrigatórios não podem ser "limpos".
    for required in ("account_id", "date", "description", "amount", "kind"):
        if required in changes and changes[required] is None:
            raise InvalidInput("Preencha todos os campos obrigatórios.")

    merged = {
        "account_id": transaction.account_id,
        "category_id": transaction.category_id,
        "kind": transaction.kind,
        "amount": transaction.amount,
        "installment_no": transaction.installment_no,
        "installment_total": transaction.installment_total,
        **changes,
    }
    # Ao virar transferência/pagamento de fatura, a categoria sai automaticamente.
    if merged["kind"] in {"transfer", "card_payment", "investment"} and "category_id" not in changes:
        merged["category_id"] = None
        changes["category_id"] = None

    try:
        check_consistency(
            merged["kind"],
            merged["amount"],
            merged["category_id"],
            merged["installment_no"],
            merged["installment_total"],
        )
    except ValueError as exc:
        raise InvalidInput(str(exc)) from None

    account = await _validate_refs(
        session,
        workspace_id,
        merged["account_id"],
        merged["category_id"],
        merged["kind"],
        require_active_account="account_id" in changes,
    )

    for field, value in changes.items():
        if field == "notes":
            value = value or None
        setattr(transaction, field, value)
    transaction.workspace_id = account.workspace_id
    transaction.investment_action = investment_action(transaction.kind, transaction.amount,
                                                      transaction.investment_action)
    if "category_id" in changes and changes["category_id"] != previous_category:
        transaction.categorization_source = "manual" if changes["category_id"] else "none"
        if changes["category_id"]:
            # Retroalimentação: a escolha do usuário vira (ou corrige) uma regra.
            await session.flush()
            book = await categorization.load_book(session, workspace_id)
            categorization.learn(
                session,
                book,
                workspace_id=workspace_id,
                user_id=user_id,
                description=transaction.description,
                transaction_kind=transaction.kind,
                category_id=changes["category_id"],
                suggested_category_id=previous_category,
                transaction_id=transaction.id,
            )

    # Mudou a categoria de uma parcela: as outras parcelas da mesma compra acompanham.
    siblings: list[Transaction] = []
    if "category_id" in changes and changes["category_id"] != previous_category:
        await session.flush()
        siblings = await installments.propagate(session, transaction, previous_category)
    await session.flush()
    await envelopes.apply(session, transaction.workspace_id, [transaction, *siblings])
    return await get_transaction(session, workspace_id, transaction.id)


async def delete_transaction(session: AsyncSession, transaction: Transaction) -> None:
    now = dt.datetime.now(dt.UTC)
    transaction.deleted_at = now
    if transaction.split_parent_id:
        # Apagar uma parte devolve o valor para o lançamento original.
        parent = await session.get(Transaction, transaction.split_parent_id)
        if parent is not None and parent.deleted_at is None:
            parent.amount += transaction.amount
    else:
        for child in await session.scalars(select(Transaction).where(Transaction.split_parent_id == transaction.id,
                                                                     Transaction.deleted_at.is_(None))):
            child.deleted_at = now
    await session.flush()


# ---------------------------------------------------------------- dividir em categorias

async def _group(session: AsyncSession, workspace_id: uuid.UUID, transaction: Transaction) -> tuple[Transaction, list[Transaction]]:
    parent = transaction
    if transaction.split_parent_id:
        parent = await get_transaction(session, workspace_id, transaction.split_parent_id)
    children = list(await session.scalars(
        _with_relations(select(Transaction))
        .where(Transaction.split_parent_id == parent.id, Transaction.deleted_at.is_(None))
        .order_by(Transaction.created_at)
        .execution_options(populate_existing=True)
    ))
    return parent, children


def _split_out(parent: Transaction, children: list[Transaction]) -> SplitOut:
    def ref(t: Transaction):
        c = t.category
        return CategoryRef(id=c.id, name=c.name, icon=c.icon, color=c.color) if c else None

    parts = [parent, *children]
    return SplitOut(parent_id=parent.id, total=sum((abs(t.amount) for t in parts), ZERO),
                    parts=[SplitPartOut(id=t.id, category=ref(t), amount=abs(t.amount)) for t in parts])


async def get_split(session: AsyncSession, workspace_id: uuid.UUID, transaction: Transaction) -> SplitOut:
    parent, children = await _group(session, workspace_id, transaction)
    return _split_out(parent, children)


async def split_transaction(session: AsyncSession, workspace_id: uuid.UUID, transaction: Transaction,
                            data: SplitIn, user_id: uuid.UUID) -> SplitOut:
    parent, children = await _group(session, workspace_id, transaction)
    if parent.kind not in ("expense", "income", "refund"):
        raise InvalidInput("Só dá para dividir despesas, ganhos e estornos.")
    total = abs(parent.amount + sum((c.amount for c in children), ZERO))
    if sum((p.amount for p in data.parts), ZERO) != total:
        brl = f"{total:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        raise InvalidInput(f"A soma das partes precisa dar R$ {brl}.")
    for p in data.parts:
        await _validate_refs(session, workspace_id, parent.account_id, p.category_id, parent.kind, False)
    sign = -1 if parent.amount < 0 else 1
    for c in children:
        await session.delete(c)
    first, *rest = data.parts
    parent.amount = sign * first.amount
    if first.category_id != parent.category_id:
        parent.category_id = first.category_id
        parent.categorization_source = "manual" if first.category_id else "none"
    for p in rest:
        session.add(Transaction(
            id=uuid.uuid4(), workspace_id=parent.workspace_id, account_id=parent.account_id,
            category_id=p.category_id,
            created_by=user_id, import_batch_id=parent.import_batch_id, date=parent.date, amount=sign * p.amount,
            kind=parent.kind, description=parent.description, notes=parent.notes, tags=list(parent.tags or []),
            categorization_source="manual" if p.category_id else "none", split_parent_id=parent.id,
        ))
    await session.flush()
    parent = await get_transaction(session, workspace_id, parent.id)
    _, children = await _group(session, workspace_id, parent)
    return _split_out(parent, children)


async def tag_summary(session: AsyncSession, workspace_id: uuid.UUID) -> list[TagSummary]:
    tag = func.unnest(Transaction.tags).label("tag")
    sub = (select(tag, Transaction.kind, Transaction.amount, Transaction.date)
           .where(in_scope(workspace_id), Transaction.deleted_at.is_(None))
           .subquery())
    rows = await session.execute(
        select(sub.c.tag, func.count(),
               func.coalesce(func.sum(case((sub.c.kind.in_(["expense", "refund"]), -sub.c.amount), else_=0)), 0),
               func.coalesce(func.sum(case((sub.c.kind == "income", sub.c.amount), else_=0)), 0),
               func.min(sub.c.date), func.max(sub.c.date))
        .group_by(sub.c.tag).order_by(func.max(sub.c.date).desc())
    )
    return [TagSummary(tag=t, count=n, expense=Decimal(e).quantize(ZERO), income=Decimal(i).quantize(ZERO),
                       first_date=a, last_date=b) for t, n, e, i, a, b in rows]
