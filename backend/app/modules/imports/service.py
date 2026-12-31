"""Importação de extratos: pré-visualização (sem gravar nada) e confirmação.

Privacidade: o arquivo chega como bytes na memória, é lido e descartado ao fim
da requisição de preview. A confirmação recebe só o JSON já revisado.
Guardamos apenas o SHA-256 do arquivo, para avisar sobre reimportação.
"""

import datetime as dt
import hashlib
import uuid
from collections import Counter
from collections.abc import Sequence
from decimal import Decimal

from fastapi import Request
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.modules.accounts.visibility import visible_accounts
from app.core.deps import WorkspaceContext
from app.modules.accounts.models import AccountBalance, FinancialAccount
from app.modules.accounts.service import get_account
from app.modules.auth.models import User
from app.modules.categories.models import Category
from app.modules.categorization import installments
from app.modules.categorization import service as categorization
from app.modules.imports.models import ImportBatch
from app.modules.imports.parsing import (
    ParsedTransaction,
    PasswordRequired,
    StatementError,
    parse_statement,
)
from app.modules.imports.parsing.enrich import enrich
from app.modules.imports.schemas import (
    ImportBatchOut,
    ImportItem,
    ImportCommitIn,
    ImportCommitOut,
    ImportPreviewOut,
    PreviewCounts,
    PreviewItem,
)
from app.modules.transactions.models import Transaction
from app.modules.transactions.schemas import investment_action, Ref, check_consistency
from app.shared.errors import (
    Conflict,
    InvalidInput,
    NotFound,
    PasswordRequiredError,
    PayloadTooLarge,
)

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MANUAL_DAYS = 2  # tolerância de data entre lançamento manual e o do extrato
CENT = Decimal("0.01")
INSTITUTION_LABEL = {"nubank": "Nubank", "itau": "Itaú", "inter": "Inter", "bradesco": "Bradesco",
                     "bb": "Banco do Brasil", "santander": "Santander", "c6": "C6", "sicoob": "Sicoob",
                     "caixa": "Caixa", "other": "outro banco"}


# ------------------------------------------------------------------ upload


async def read_upload(request: Request) -> bytes:
    """Lê o corpo cru da requisição para a memória, com limite de tamanho.

    Não usamos multipart/UploadFile de propósito: ele grava em arquivo temporário
    em disco acima de ~1 MB, o que violaria a regra de privacidade.
    """
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > MAX_UPLOAD_BYTES:
        raise PayloadTooLarge("Arquivo muito grande (máximo 5 MB).")
    buffer = bytearray()
    async for chunk in request.stream():
        buffer.extend(chunk)
        if len(buffer) > MAX_UPLOAD_BYTES:
            raise PayloadTooLarge("Arquivo muito grande (máximo 5 MB).")
    if not buffer:
        raise InvalidInput("Nenhum arquivo foi enviado.")
    return bytes(buffer)


# ----------------------------------------------------------------- helpers


def dedup_hashes(account_id: uuid.UUID, txs: Sequence[ParsedTransaction]) -> list[str]:
    """Hash por (conta, data, valor, n-ésima ocorrência desse par no arquivo).

    Não usa a descrição: o mesmo lançamento vem escrito diferente no CSV, no PDF e
    no OFX. A ocorrência diferencia compras legítimas iguais no mesmo dia.
    """
    seen: Counter[tuple[str, str]] = Counter()
    result = []
    for tx in txs:
        key = (tx.date.isoformat(), f"{tx.amount:.2f}")
        occurrence = seen[key]
        seen[key] += 1
        raw = f"{account_id}|{key[0]}|{key[1]}|{occurrence}"
        result.append(hashlib.sha256(raw.encode()).hexdigest())
    return result


async def _active_hashes(session: AsyncSession, workspace_id: uuid.UUID, hashes: list[str]) -> set[str]:
    if not hashes:
        return set()
    rows = await session.scalars(
        select(Transaction.dedup_hash).where(
            Transaction.workspace_id == workspace_id,
            Transaction.dedup_hash.in_(hashes),
            Transaction.deleted_at.is_(None),
        )
    )
    return {h for h in rows if h}


async def _usable_account(session: AsyncSession, workspace_id: uuid.UUID, account_id: uuid.UUID):
    account = await get_account(session, workspace_id, account_id)
    if account.archived_at is not None:
        raise InvalidInput("Esta conta está arquivada.")
    return account


# ----------------------------------------------------------------- preview


async def preview(
    session: AsyncSession,
    ctx: WorkspaceContext,
    account_id: uuid.UUID,
    data: bytes,
    password: str | None,
) -> ImportPreviewOut:
    account = await _usable_account(session, ctx.workspace.id, account_id)
    file_sha256 = hashlib.sha256(data).hexdigest()

    try:
        statement = await run_in_threadpool(parse_statement, data, password)
    except PasswordRequired as exc:
        raise PasswordRequiredError(str(exc)) from None
    except StatementError as exc:
        raise InvalidInput(str(exc)) from None
    finally:
        del data  # o arquivo não é mais necessário

    # "Pix para mim mesmo" é reconhecido pelo nome do titular da conta (pode ser outra pessoa do grupo).
    holder = await session.get(User, account.owner_id) if account.owner_id else None
    enrich(statement, holder.name if holder else ctx.user.name)
    txs = statement.transactions
    for tx in txs:
        tx.amount = tx.amount.quantize(CENT)
    warnings = list(statement.warnings)

    if statement.statement_kind == "credit_card" and account.type != "credit_card":
        warnings.append("Este arquivo é de cartão de crédito, mas a conta escolhida não é um cartão.")
    if statement.statement_kind == "checking" and account.type == "credit_card":
        warnings.append("Este arquivo é de conta corrente, mas a conta escolhida é um cartão.")
    if statement.institution != "other" and account.institution not in {"other", statement.institution}:
        warnings.append(
            f"O arquivo parece ser do {INSTITUTION_LABEL[statement.institution]}, "
            f"mas a conta escolhida é do {INSTITUTION_LABEL.get(account.institution, account.institution)}."
        )
    previous = await session.scalar(
        select(ImportBatch)
        .where(
            ImportBatch.workspace_id == account.workspace_id,
            ImportBatch.file_sha256 == file_sha256,
            ImportBatch.reverted_at.is_(None),
        )
        .order_by(ImportBatch.created_at.desc())
        .limit(1)
    )
    if previous is not None:
        warnings.append(f"Este arquivo já foi importado em {previous.created_at:%d/%m/%Y}.")
    if not txs:
        warnings.append("Nenhum lançamento encontrado no arquivo.")

    hashes = dedup_hashes(account.id, txs)
    existing = await _active_hashes(session, account.workspace_id, hashes)

    # Lançamentos manuais (sem hash, ex.: lançamento rápido no celular) na mesma conta, com o mesmo
    # valor e até 2 dias de diferença: possível duplicata (o banco às vezes registra no dia seguinte).
    manual: list[tuple[dt.date, Decimal]] = []
    if txs:
        # Lançamento dividido em categorias conta pelo total da divisão; as partes não contam sozinhas.
        parts = (
            select(Transaction.split_parent_id.label("pid"), func.sum(Transaction.amount).label("amount"))
            .where(Transaction.account_id == account.id, Transaction.split_parent_id.is_not(None),
                   Transaction.deleted_at.is_(None))
            .group_by(Transaction.split_parent_id).subquery()
        )
        rows = await session.execute(
            select(Transaction.date, Transaction.amount + func.coalesce(parts.c.amount, 0))
            .outerjoin(parts, parts.c.pid == Transaction.id)
            .where(
                Transaction.account_id == account.id,
                Transaction.deleted_at.is_(None),
                Transaction.dedup_hash.is_(None),
                Transaction.split_parent_id.is_(None),
                Transaction.date >= min(t.date for t in txs) - dt.timedelta(days=MANUAL_DAYS),
                Transaction.date <= max(t.date for t in txs) + dt.timedelta(days=MANUAL_DAYS),
            )
        )
        manual = [(day, amount) for day, amount in rows]

    def take_manual(day: dt.date, amount: Decimal) -> bool:
        best = min(
            (m for m in manual if m[1] == amount and abs((m[0] - day).days) <= MANUAL_DAYS),
            key=lambda m: abs((m[0] - day).days),
            default=None,
        )
        if best is None:
            return False
        manual.remove(best)
        return True

    book = await categorization.load_book(session, ctx.workspace.id)
    items: list[PreviewItem] = []
    # Parcela de uma compra já categorizada: mantém a categoria das parcelas anteriores.
    series = await installments.categories_for(session, account.id, txs)
    for tx, dedup_hash, same_purchase in zip(txs, hashes, series, strict=True):
        suggestion = categorization.suggest(book, tx.description, tx.kind, tx.category_hint)
        if same_purchase is not None:
            suggestion = categorization.Suggestion(same_purchase, installments.SOURCE, 1.0)
        if dedup_hash in existing:
            status = "duplicate"
        elif take_manual(tx.date, tx.amount):
            status = "possible_duplicate"
        else:
            status = "new"
        items.append(
            PreviewItem(
                dedup_hash=dedup_hash,
                date=tx.date,
                description=(tx.description or "Lançamento")[:500],
                amount=tx.amount,
                kind=tx.kind,
                category_id=suggestion.category_id if suggestion else None,
                suggested_category_id=suggestion.category_id if suggestion else None,
                suggestion_source=suggestion.source if suggestion else None,
                installment_no=tx.installment_no,
                installment_total=tx.installment_total,
                external_id=tx.external_id,
                notes=tx.notes,
                status=status,
            )
        )

    counts = Counter(item.status for item in items)
    balance = statement.balance if account.type in ("checking", "cash") else None
    return ImportPreviewOut(
        balance_date=balance[0] if balance else None,
        balance_amount=balance[1] if balance else None,
        account_id=account.id,
        institution=statement.institution,
        statement_kind=statement.statement_kind,
        file_format=statement.file_format,
        file_sha256=file_sha256,
        period_start=statement.period_start or min((t.date for t in txs), default=None),
        period_end=statement.period_end or max((t.date for t in txs), default=None),
        warnings=warnings,
        counts=PreviewCounts(
            total=len(items),
            new=counts["new"],
            duplicate=counts["duplicate"],
            possible_duplicate=counts["possible_duplicate"],
        ),
        items=items,
    )


# ------------------------------------------------------------------ commit


async def commit(
    session: AsyncSession, ctx: WorkspaceContext, payload: ImportCommitIn
) -> ImportCommitOut:
    workspace_id = ctx.workspace.id
    account = await _usable_account(session, workspace_id, payload.account_id)
    home = account.workspace_id  # a importação e os lançamentos moram onde a conta mora

    hashes = [item.dedup_hash for item in payload.items]
    if len(set(hashes)) != len(hashes):
        raise InvalidInput("A importação contém lançamentos repetidos.")

    for index, item in enumerate(payload.items, start=1):
        try:
            check_consistency(
                item.kind, item.amount, item.category_id, item.installment_no, item.installment_total
            )
        except ValueError as exc:
            raise InvalidInput(f"Lançamento {index} ({item.description}): {exc}") from None

    category_ids = {item.category_id for item in payload.items if item.category_id}
    if category_ids:
        found = await session.scalars(
            select(Category).where(
                Category.id.in_(category_ids),
                or_(Category.workspace_id.in_({workspace_id, home}), Category.workspace_id.is_(None)),
            )
        )
        categories = {c.id: c for c in found}
        for item in payload.items:
            if item.category_id is None:
                continue
            category = categories.get(item.category_id)
            if category is None:
                raise NotFound("Categoria não encontrada.")
            expected = "income" if item.kind == "income" else "expense"
            if category.kind != expected:
                raise InvalidInput(f"A categoria de “{item.description}” não combina com o tipo.")

    existing = await _active_hashes(session, home, hashes)
    to_insert = [item for item in payload.items if item.dedup_hash not in existing]

    batch = ImportBatch(
        workspace_id=home,
        account_id=account.id,
        created_by=ctx.user.id,
        institution=payload.institution,
        file_format=payload.file_format,
        statement_kind=payload.statement_kind,
        file_sha256=payload.file_sha256,
        period_start=payload.period_start,
        period_end=payload.period_end,
        rows_total=len(payload.items),
        rows_imported=len(to_insert),
        rows_skipped=len(payload.items) - len(to_insert),
    )
    session.add(batch)
    await session.flush()
    if payload.balance_date and payload.balance_amount is not None and account.type in ("checking", "cash"):
        session.add(AccountBalance(account_id=account.id, date=payload.balance_date, amount=payload.balance_amount,
                                   source="statement", import_batch_id=batch.id, created_by=ctx.user.id))

    book = await categorization.load_book(session, workspace_id)
    created: list[tuple[Transaction, ImportItem]] = []
    for item in to_insert:
        kept = item.category_id is not None and item.category_id == item.suggested_category_id
        source = (item.suggestion_source or "import") if kept else ("manual" if item.category_id else "none")
        transaction = Transaction(
            id=uuid.uuid4(),
            workspace_id=home,
            account_id=account.id,
            category_id=item.category_id,
            created_by=ctx.user.id,
            import_batch_id=batch.id,
            date=item.date,
            amount=item.amount,
            kind=item.kind,
            description=item.description,
            notes=item.notes or None,
            installment_no=item.installment_no,
            installment_total=item.installment_total,
            categorization_source=source,
            investment_action=investment_action(item.kind, item.amount, None),
            dedup_hash=item.dedup_hash,
            external_id=item.external_id,
        )
        session.add(transaction)
        created.append((transaction, item))
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        raise Conflict("Estes lançamentos acabaram de ser importados. Atualize a página.") from None

    # Parcelas que ficaram sem categoria herdam a da mesma compra (inclusive deste lote).
    if await installments.fill_uncategorized(session, account.id, [t for t, _ in created]):
        await session.flush()

    # Gastos de categorias de caixinhas saem delas (e não do mês).
    from app.modules.envelopes import service as envelopes

    await envelopes.apply(session, home, [t for t, _ in created])

    # Retroalimentação: cada categoria confirmada ou corrigida na revisão ensina as regras.
    for transaction, item in created:
        if item.category_id is not None:
            categorization.learn(
                session,
                book,
                workspace_id=workspace_id,
                user_id=ctx.user.id,
                description=item.description,
                transaction_kind=item.kind,
                category_id=item.category_id,
                suggested_category_id=item.suggested_category_id,
                transaction_id=transaction.id,
            )
    await session.flush()

    if payload.file_format != "pluggy":
        # Extrato importado depois do Open Finance: o do extrato fica, o repetido do Open Finance sai.
        from app.modules.openfinance.service import reconcile

        await reconcile(session, account.id)

    return ImportCommitOut(batch_id=batch.id, imported=len(to_insert), skipped=batch.rows_skipped)


# ---------------------------------------------------------- histórico/undo


async def list_batches(
    session: AsyncSession, workspace_id: uuid.UUID, limit: int = 20, offset: int = 0
) -> list[ImportBatchOut]:
    rows = await session.execute(
        select(ImportBatch, FinancialAccount.name, User.id, User.name)
        .join(FinancialAccount, FinancialAccount.id == ImportBatch.account_id)
        .outerjoin(User, User.id == ImportBatch.created_by)
        .where(ImportBatch.account_id.in_(visible_accounts(workspace_id)))
        .order_by(ImportBatch.created_at.desc(), ImportBatch.id)
        .offset(offset)
        .limit(limit)
    )
    return [
        ImportBatchOut(
            id=batch.id,
            account=Ref(id=batch.account_id, name=account_name),
            institution=batch.institution,
            file_format=batch.file_format,
            statement_kind=batch.statement_kind,
            period_start=batch.period_start,
            period_end=batch.period_end,
            rows_total=batch.rows_total,
            rows_imported=batch.rows_imported,
            rows_skipped=batch.rows_skipped,
            created_by=Ref(id=user_id, name=user_name) if user_id else None,
            created_at=batch.created_at,
            reverted_at=batch.reverted_at,
        )
        for batch, account_name, user_id, user_name in rows
    ]


async def revert_batch(session: AsyncSession, workspace_id: uuid.UUID, batch_id: uuid.UUID) -> int:
    """Desfaz uma importação: exclui (soft delete) os lançamentos que ela criou."""
    batch = await session.scalar(
        select(ImportBatch).where(ImportBatch.id == batch_id,
                                  ImportBatch.account_id.in_(visible_accounts(workspace_id)))
    )
    if batch is None:
        raise NotFound("Importação não encontrada.")
    if batch.reverted_at is not None:
        raise Conflict("Esta importação já foi desfeita.")
    now = dt.datetime.now(dt.UTC)
    batch.reverted_at = now
    await session.execute(delete(AccountBalance).where(AccountBalance.import_batch_id == batch.id))
    result = await session.execute(
        update(Transaction)
        .where(Transaction.import_batch_id == batch.id, Transaction.deleted_at.is_(None))
        .values(deleted_at=now)
    )
    await session.flush()
    return result.rowcount or 0
