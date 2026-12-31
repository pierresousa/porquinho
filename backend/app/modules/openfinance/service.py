"""Open Finance pelo Meu Pluggy: cada pessoa usa a própria credencial, guardada cifrada.

Fluxo: a pessoa salva Client ID/Secret (validados no Pluggy antes de guardar) → conecta o
Meu Pluggy pelo widget (ou cola o id da conexão) → escolhe em qual conta do Porquinho entra
cada conta do banco → sincroniza (botão ou automático uma vez por dia, ao abrir o app).

Cada sincronização vira uma importação comum (aparece no histórico e pode ser desfeita),
com as mesmas regras de duplicatas dos extratos. Lançamento já visto pelo Pluggy (mesmo id)
nunca volta, nem se a pessoa tiver apagado.
"""

import datetime as dt
import hashlib
import uuid
from decimal import Decimal, InvalidOperation

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.accounts.visibility import account_filter, is_visible
from app.core.deps import WorkspaceContext
from app.modules.accounts.models import AccountBalance, FinancialAccount
from app.modules.accounts.schemas import AccountIn
from app.modules.accounts.service import create_account, get_account
from app.modules.auth.models import User
from app.modules.categorization import installments
from app.modules.categorization import service as categorization
from app.modules.categorization.engine import RuleBook
from app.modules.imports import service as imports
from app.modules.imports.parsing.enrich import enrich
from app.modules.imports.parsing.types import ParsedStatement
from app.modules.imports.models import ImportBatch
from app.modules.imports.schemas import ImportCommitIn, ImportItem
from app.modules.openfinance import convert, vault
from app.modules.openfinance.client import Pluggy, PluggyError
from app.modules.openfinance.models import PluggyAccount, PluggyConnection, PluggyItem
from app.modules.openfinance.schemas import (
    AccountLinkIn,
    ConnectionOut,
    ItemOut,
    OpenFinanceNotice,
    OpenFinanceOut,
    PluggyAccountOut,
    SyncAccountOut,
    SyncOut,
)
from app.modules.transactions.models import Transaction
from app.modules.transactions.schemas import Ref
from app.shared.errors import Conflict, InvalidInput, NotFound, TooManyRequests

MATCH_DAYS = 3  # o mesmo lançamento pode vir com data de compra (extrato) ou de lançamento (Open Finance)
INSTALLMENT_MATCH_DAYS = 45  # parcela: o extrato pode trazer a data da compra original
FIRST_SYNC_DAYS = 90  # primeira vez: os últimos 3 meses
OVERLAP_DAYS = 10  # depois: volta alguns dias, porque o banco às vezes lança com atraso
CARD_OVERLAP_DAYS = 45  # cartão: a fatura aberta inteira, que o banco redata/confirma ao fechar
MANUAL_COOLDOWN = dt.timedelta(minutes=2)
SECRET_DAYS = 180  # validade de um Client Secret do Pluggy
WARN_DAYS = 15  # avisa a partir de 15 dias antes de vencer
CATEGORIZED = {"income", "expense", "refund"}


def _unavailable() -> InvalidInput:
    return InvalidInput("A conexão com o Open Finance não está ativada neste servidor.")


def _to_input(exc: PluggyError) -> InvalidInput:
    return InvalidInput(str(exc))


async def _connection(session: AsyncSession, ctx: WorkspaceContext, *, lock: bool = False) -> PluggyConnection | None:
    query = select(PluggyConnection).where(PluggyConnection.workspace_id == ctx.workspace.id,
                                           PluggyConnection.user_id == ctx.user.id)
    if lock:
        query = query.with_for_update(skip_locked=True).execution_options(populate_existing=True)
    return await session.scalar(query)


async def _require(session: AsyncSession, ctx: WorkspaceContext) -> PluggyConnection:
    conn = await _connection(session, ctx)
    if conn is None:
        raise NotFound("Salve primeiro a sua credencial do Pluggy.")
    return conn


def _session(conn: PluggyConnection) -> Pluggy:
    try:
        client_id, secret = vault.open_(conn.id, conn.credentials)
    except vault.VaultUnavailable:
        raise _unavailable() from None
    except vault.VaultError:
        raise InvalidInput("Não foi possível usar a credencial guardada. Salve o Client ID e o Secret de novo.") from None
    return Pluggy(client_id, secret)


# ------------------------------------------------------------------- leitura


def _days(n: int) -> str:
    return "amanhã" if n == 1 else "hoje" if n == 0 else f"em {n} dias"


def connection_notices(conn: PluggyConnection, items: list[PluggyItem], today: dt.date,
                       who: str | None = None) -> list[OpenFinanceNotice]:
    """O que vai parar (ou parou) de funcionar: Client Secret, autorização do banco, conexão com erro."""
    prefix = f"Open Finance de {who}: " if who else ""
    out: list[OpenFinanceNotice] = []
    if conn.status in ("expired", "invalid"):
        out.append(OpenFinanceNotice(
            key=f"of:{conn.id}:cred:{conn.status}", level="expired", due=None,
            text=prefix + "a credencial do Pluggy parou de funcionar. Gere um Client Secret novo e salve no Porquinho."))
    elif conn.secret_expires_on is not None:
        left = (conn.secret_expires_on - today).days
        if left < 0:
            out.append(OpenFinanceNotice(
                key=f"of:{conn.id}:secret:{conn.secret_expires_on}:expired", level="expired", due=conn.secret_expires_on,
                text=prefix + "o Client Secret do Pluggy venceu. Gere um novo no painel do Pluggy e salve no Porquinho."))
        elif left <= WARN_DAYS:
            stage = "3" if left <= 3 else "15"
            note = " (data estimada: confira no painel do Pluggy)" if conn.secret_expiry_estimated else ""
            out.append(OpenFinanceNotice(
                key=f"of:{conn.id}:secret:{conn.secret_expires_on}:{stage}", level="soon", due=conn.secret_expires_on,
                text=prefix + f"o Client Secret do Pluggy vence {_days(left)}{note}. "
                              "Gere um novo no painel e salve no Porquinho antes disso."))
    for item in items:
        name = item.connector_name or "conexão"
        if item.status in ("LOGIN_ERROR", "OUTDATED"):
            out.append(OpenFinanceNotice(
                key=f"of:{item.id}:status:{item.status}", level="expired", due=None,
                text=prefix + f"a conexão {name} precisa ser autorizada de novo no Meu Pluggy."))
            continue
        if item.consent_expires_at is None:
            continue
        due = item.consent_expires_at.astimezone(convert.BRT).date()
        left = (due - today).days
        if left < 0:
            out.append(OpenFinanceNotice(
                key=f"of:{item.id}:consent:{due}:expired", level="expired", due=due,
                text=prefix + f"a autorização do banco ({name}) venceu. Renove no Meu Pluggy para voltar a importar."))
        elif left <= WARN_DAYS:
            stage = "3" if left <= 3 else "15"
            out.append(OpenFinanceNotice(
                key=f"of:{item.id}:consent:{due}:{stage}", level="soon", due=due,
                text=prefix + f"a autorização do banco ({name}) vence {_days(left)}. "
                              "Renove no Meu Pluggy para não parar de importar."))
    return out


async def workspace_notices(session: AsyncSession, workspace_id: uuid.UUID,
                            today: dt.date | None = None) -> list[OpenFinanceNotice]:
    """Avisos de todas as conexões do espaço (num grupo, com o nome de quem conectou)."""
    today = today or convert.today_brt()
    conns = list(await session.scalars(select(PluggyConnection).where(PluggyConnection.workspace_id == workspace_id)))
    if not conns:
        return []
    from app.modules.workspaces.models import Workspace, WorkspaceType

    ws = await session.get(Workspace, workspace_id)
    group = ws is not None and ws.type == WorkspaceType.group
    out: list[OpenFinanceNotice] = []
    for conn in conns:
        items = list(await session.scalars(select(PluggyItem).where(PluggyItem.connection_id == conn.id)))
        who = None
        if group:
            user = await session.get(User, conn.user_id)
            who = user.name.split()[0] if user and user.name else None
        out.extend(connection_notices(conn, items, today, who))
    return out


async def overview(session: AsyncSession, ctx: WorkspaceContext) -> OpenFinanceOut:
    available = vault.available()
    conn = await _connection(session, ctx)
    if conn is None:
        return OpenFinanceOut(available=available, connection=None)
    items = list(await session.scalars(
        select(PluggyItem).where(PluggyItem.connection_id == conn.id).order_by(PluggyItem.created_at)))
    links = list(await session.scalars(
        select(PluggyAccount).where(PluggyAccount.connection_id == conn.id).order_by(PluggyAccount.type,
                                                                                    PluggyAccount.name)))
    mine = list(await session.scalars(
        select(FinancialAccount).where(account_filter(ctx.workspace.id),
                                       FinancialAccount.archived_at.is_(None),
                                       FinancialAccount.type.in_(("checking", "credit_card")))
        .order_by(FinancialAccount.created_at)))
    by_id = {a.id: a for a in mine}
    taken = {pa.account_id for pa in links if pa.account_id}
    accounts = []
    for pa in links:
        kind = convert.account_type(pa.type)
        suggested = None
        if pa.account_id is None and not pa.ignored:
            inst = convert.institution_of(pa.name)
            same = [a for a in mine if a.type == kind and a.id not in taken]
            match = [a for a in same if a.institution == inst and inst != "other"]
            if len(match) == 1:
                suggested = match[0].id
        target = by_id.get(pa.account_id) if pa.account_id else None
        accounts.append(PluggyAccountOut(
            id=pa.id, item_id=pa.item_id, name=pa.name, type=kind, number_hint=pa.number_hint,
            account=Ref(id=target.id, name=target.name) if target else None, ignored=pa.ignored,
            suggested_account_id=suggested, synced_until=pa.synced_until, last_imported=pa.last_imported,
        ))
    return OpenFinanceOut(available=available, connection=ConnectionOut(
        client_id_hint=conn.client_id_hint, status=conn.status, last_error=conn.last_error,
        secret_expires_on=conn.secret_expires_on, secret_expiry_estimated=conn.secret_expiry_estimated,
        notices=connection_notices(conn, items, convert.today_brt()),
        last_sync_at=conn.last_sync_at, synced_today=conn.last_sync_day == convert.today_brt(),
        items=[ItemOut(item_id=i.item_id, connector_name=i.connector_name, status=i.status,
                       consent_expires_at=i.consent_expires_at) for i in items],
        accounts=accounts,
    ))


# ---------------------------------------------------------------- credencial


async def save_credentials(session: AsyncSession, ctx: WorkspaceContext, client_id: str, client_secret: str,
                           expires_on: dt.date | None = None) -> None:
    if not vault.available():
        raise _unavailable()
    # Só guarda o que o Pluggy aceitou.
    try:
        async with Pluggy(client_id, client_secret) as pluggy:
            await pluggy.authenticate()
    except PluggyError as exc:
        raise _to_input(exc) from None
    conn = await _connection(session, ctx)
    if conn is None:
        conn = PluggyConnection(id=uuid.uuid4(), workspace_id=ctx.workspace.id, user_id=ctx.user.id,
                                credentials="", client_id_hint="")
        session.add(conn)
    conn.credentials = vault.seal(conn.id, client_id, client_secret)
    conn.client_id_hint = client_id[-4:]
    # Secret novo: vale 180 dias a partir de quando foi gerado. Sem a data do painel, contamos de hoje.
    conn.secret_expires_on = expires_on or convert.today_brt() + dt.timedelta(days=SECRET_DAYS)
    conn.secret_expiry_estimated = expires_on is None
    conn.status = "ok"
    conn.last_error = None
    await session.flush()


async def set_secret_expiry(session: AsyncSession, ctx: WorkspaceContext, expires_on: dt.date) -> None:
    conn = await _require(session, ctx)
    conn.secret_expires_on = expires_on
    conn.secret_expiry_estimated = False
    await session.flush()


async def disconnect(session: AsyncSession, ctx: WorkspaceContext) -> None:
    """Apaga a credencial, as conexões e os vínculos. Os lançamentos já importados ficam."""
    conn = await _connection(session, ctx)
    if conn is not None:
        await session.delete(conn)
        await session.flush()


async def connect_token(session: AsyncSession, ctx: WorkspaceContext, item_id: str | None) -> str:
    """Token de uso único para o widget do Pluggy no navegador (só enxerga a própria conexão)."""
    conn = await _require(session, ctx)
    try:
        async with _session(conn) as pluggy:
            return await pluggy.connect_token(str(ctx.user.id), item_id)
    except PluggyError as exc:
        raise _to_input(exc) from None


# ------------------------------------------------------------------ conexões


def _parse_dt(value: object) -> dt.datetime | None:
    if not value:
        return None
    try:
        return dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


async def _refresh_item(session: AsyncSession, conn: PluggyConnection, pluggy: Pluggy,
                        item_id: str) -> list[dict]:
    """Atualiza o estado da conexão e a lista de contas dela. Devolve as contas como vieram do Pluggy."""
    data = await pluggy.item(item_id)
    item = await session.scalar(select(PluggyItem).where(PluggyItem.connection_id == conn.id,
                                                         PluggyItem.item_id == item_id))
    if item is None:
        item = PluggyItem(connection_id=conn.id, item_id=item_id)
        session.add(item)
    connector = data.get("connector") or {}
    item.connector_name = str(connector.get("name"))[:80] if connector.get("name") else None
    item.status = str(data.get("status"))[:40] if data.get("status") else None
    item.consent_expires_at = _parse_dt(data.get("consentExpiresAt"))

    raw_accounts = await pluggy.accounts(item_id)
    for acc in raw_accounts:
        pid = str(acc.get("id") or "")
        if not pid:
            continue
        link = await session.scalar(select(PluggyAccount).where(PluggyAccount.connection_id == conn.id,
                                                                PluggyAccount.pluggy_account_id == pid))
        if link is None:
            link = PluggyAccount(connection_id=conn.id, pluggy_account_id=pid[:64], item_id=item_id)
            session.add(link)
        kind = "CREDIT" if acc.get("type") == "CREDIT" else "BANK"
        label = str(acc.get("marketingName") or acc.get("name") or ("Cartão" if kind == "CREDIT" else "Conta"))
        link.name = label[:120]
        link.type = kind
        link.subtype = str(acc.get("subtype"))[:30] if acc.get("subtype") else None
        link.number_hint = convert.last4(acc.get("number"))
    await session.flush()
    return raw_accounts


async def add_item(session: AsyncSession, ctx: WorkspaceContext, item_id: str) -> None:
    conn = await _require(session, ctx)
    try:
        async with _session(conn) as pluggy:
            await _refresh_item(session, conn, pluggy, item_id)
    except PluggyError as exc:
        if exc.code == "not_found":
            raise NotFound("Conexão não encontrada na sua aplicação do Pluggy. Confira o id.") from None
        raise _to_input(exc) from None


async def remove_item(session: AsyncSession, ctx: WorkspaceContext, item_id: str) -> None:
    conn = await _require(session, ctx)
    await session.execute(delete(PluggyAccount).where(PluggyAccount.connection_id == conn.id,
                                                      PluggyAccount.item_id == item_id))
    await session.execute(delete(PluggyItem).where(PluggyItem.connection_id == conn.id,
                                                   PluggyItem.item_id == item_id))
    await session.flush()


async def link_account(session: AsyncSession, ctx: WorkspaceContext, link_id: uuid.UUID,
                       payload: AccountLinkIn) -> None:
    conn = await _require(session, ctx)
    link = await session.scalar(select(PluggyAccount).where(PluggyAccount.id == link_id,
                                                            PluggyAccount.connection_id == conn.id))
    if link is None:
        raise NotFound("Conta do Pluggy não encontrada.")
    kind = convert.account_type(link.type)
    if payload.ignored:
        link.account_id, link.ignored = None, True
    elif payload.create:
        account = await create_account(session, ctx.workspace.id, ctx.user.id, AccountIn(
            name=link.name[:80], type=kind, institution=convert.institution_of(link.name)))  # type: ignore[arg-type]
        link.account_id, link.ignored = account.id, False
    elif payload.account_id:
        account = await get_account(session, ctx.workspace.id, payload.account_id)
        if account.archived_at is not None:
            raise InvalidInput("Esta conta está arquivada.")
        if account.type != kind:
            raise InvalidInput("Escolha uma conta do mesmo tipo (conta corrente com conta, cartão com cartão).")
        other = await session.scalar(select(PluggyAccount).where(PluggyAccount.connection_id == conn.id,
                                                                 PluggyAccount.account_id == account.id,
                                                                 PluggyAccount.id != link.id))
        if other is not None:
            raise Conflict("Essa conta do Porquinho já recebe outra conta do banco.")
        if link.account_id != account.id:
            link.synced_until = None  # destino novo: começa a janela do zero
        link.account_id, link.ignored = account.id, False
    else:
        link.account_id, link.ignored = None, False
    await session.flush()


# -------------------------------------------------------------- sincronizar


def _decimal(value: object) -> Decimal | None:
    if value is None:
        return None
    try:
        return Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return None


def _full_amount(t: Transaction) -> Decimal:
    """Valor como o banco vê: num lançamento dividido em categorias, a soma das partes."""
    return getattr(t, "_split_total", None) or t.amount


async def _with_split_totals(session: AsyncSession, rows: list[Transaction]) -> list[Transaction]:
    """Marca em cada lançamento dividido o total da divisão (para casar com o valor do banco)."""
    if rows:
        sums = dict((await session.execute(
            select(Transaction.split_parent_id, func.sum(Transaction.amount))
            .where(Transaction.split_parent_id.in_([t.id for t in rows]), Transaction.deleted_at.is_(None))
            .group_by(Transaction.split_parent_id))).all())
        for t in rows:
            if t.id in sums:
                t._split_total = t.amount + sums[t.id]  # type: ignore[attr-defined]
    return rows


def _same(a_amount: Decimal, a_date: dt.date, a_no: int | None, a_total: int | None, b: Transaction) -> int | None:
    """Distância em dias se ``b`` parece o mesmo lançamento; None se não parece."""
    if _full_amount(b) != a_amount:
        return None
    gap = abs((b.date - a_date).days)
    if a_total and b.installment_total:
        if (a_no, a_total) != (b.installment_no, b.installment_total):
            return None
        return gap if gap <= INSTALLMENT_MATCH_DAYS else None
    return gap if gap <= MATCH_DAYS else None


def _take(pool: list[Transaction], amount: Decimal, day: dt.date, no: int | None,
          total: int | None) -> Transaction | None:
    """Tira do ``pool`` o lançamento mais próximo que pareça o mesmo (casamento um a um)."""
    best: tuple[int, Transaction] | None = None
    for t in pool:
        gap = _same(amount, day, no, total, t)
        if gap is not None and (best is None or gap < best[0]):
            best = (gap, t)
    if best is None:
        return None
    pool.remove(best[1])
    return best[1]


def _not_pluggy():
    """Lançamentos que não vieram do Open Finance (extratos importados ou lançados à mão)."""
    pluggy_batches = select(ImportBatch.id).where(ImportBatch.file_format == "pluggy")
    return or_(Transaction.import_batch_id.is_(None), Transaction.import_batch_id.not_in(pluggy_batches))


async def _others(session: AsyncSession, account_id: uuid.UUID, start: dt.date, end: dt.date) -> list[Transaction]:
    return await _with_split_totals(session, list(await session.scalars(
        select(Transaction).where(
            Transaction.account_id == account_id, Transaction.deleted_at.is_(None),
            Transaction.split_parent_id.is_(None), _not_pluggy(),
            Transaction.date >= start - dt.timedelta(days=INSTALLMENT_MATCH_DAYS),
            Transaction.date <= end + dt.timedelta(days=INSTALLMENT_MATCH_DAYS),
        ).order_by(Transaction.date)
    )))


async def reconcile(session: AsyncSession, account_id: uuid.UUID) -> int:
    """Apaga (soft delete) lançamentos do Open Finance que repetem um do extrato ou lançado à mão.

    Fica o do extrato: costuma ter a data da compra e as categorias que a pessoa já revisou.
    O apagado guarda o id do Pluggy, então não volta nas próximas sincronizações.
    """
    pluggy_batches = select(ImportBatch.id).where(ImportBatch.file_format == "pluggy")
    mine = list(await session.scalars(
        select(Transaction).where(
            Transaction.account_id == account_id, Transaction.deleted_at.is_(None),
            Transaction.split_parent_id.is_(None), Transaction.import_batch_id.in_(pluggy_batches),
        ).order_by(Transaction.date)
    ))
    if not mine:
        return 0
    has_parts = set(await session.scalars(
        select(Transaction.split_parent_id).where(Transaction.split_parent_id.in_([t.id for t in mine]),
                                                  Transaction.deleted_at.is_(None))))
    pool = await _others(session, account_id, min(t.date for t in mine), max(t.date for t in mine))
    now = dt.datetime.now(dt.UTC)
    removed = 0
    for t in mine:
        if t.id in has_parts:
            continue
        twin = _take(pool, t.amount, t.date, t.installment_no, t.installment_total)
        if twin is not None:
            if twin.category_id is None and t.category_id is not None and twin.kind == t.kind:
                twin.category_id = t.category_id  # não perde a categoria escolhida
            t.deleted_at = now
            removed += 1
    if removed:
        await session.flush()
    return removed


async def _refresh(session: AsyncSession, row: Transaction, tx) -> None:
    """Atualiza data e valor de um lançamento que o banco confirmou (a categoria da pessoa fica).

    Lançamento dividido em categorias: o valor do banco é o total da divisão. O lançamento principal
    guarda só a 1ª parte, então compara com a soma das partes e, se o banco mudou o total, só a 1ª
    parte absorve a diferença (as outras ficam como a pessoa dividiu).
    """
    parts = list(await session.scalars(select(Transaction).where(
        Transaction.split_parent_id == row.id, Transaction.deleted_at.is_(None))))
    if row.date != tx.date:
        row.date = tx.date
        for part in parts:
            part.date = tx.date
    if row.kind != tx.kind:
        return
    total = row.amount + sum((p.amount for p in parts), Decimal(0))
    if total == tx.amount:
        return
    first = tx.amount - sum((p.amount for p in parts), Decimal(0))
    if parts and (first == 0 or (first > 0) != (tx.amount > 0)):
        return  # o novo total não cabe na divisão: deixa como a pessoa fez
    row.amount = first


async def _vanished(session: AsyncSession, account_id: uuid.UUID, start: dt.date, end: dt.date,
                    current_ids: set[str]) -> list[Transaction]:
    pluggy_batches = select(ImportBatch.id).where(ImportBatch.file_format == "pluggy")
    rows = await session.scalars(select(Transaction).where(
        Transaction.account_id == account_id, Transaction.deleted_at.is_(None),
        Transaction.import_batch_id.in_(pluggy_batches), Transaction.split_parent_id.is_(None),
        # Só dentro da janela buscada: o que ficou antes dela não veio porque não foi pedido.
        Transaction.date >= start, Transaction.date <= end,
    ).order_by(Transaction.date))
    return await _with_split_totals(session, [t for t in rows if t.external_id not in current_ids])


async def _sync_account(session: AsyncSession, ctx: WorkspaceContext, pluggy: Pluggy, link: PluggyAccount,
                        account: FinancialAccount, raw_account: dict | None, holder: str | None,
                        book: RuleBook) -> int:
    today = convert.today_brt()
    overlap = CARD_OVERLAP_DAYS if link.type == "CREDIT" else OVERLAP_DAYS
    start = (link.synced_until - dt.timedelta(days=overlap)) if link.synced_until \
        else today - dt.timedelta(days=FIRST_SYNC_DAYS)
    raw = await pluggy.transactions(link.pluggy_account_id, start.isoformat(), today.isoformat())
    txs = convert.transactions(link.type, raw)
    statement_kind = "credit_card" if link.type == "CREDIT" else "checking"
    enrich(ParsedStatement("other", statement_kind, "pluggy", txs), holder)

    hashes = imports.dedup_hashes(account.id, txs)
    ids = sorted({i for t in txs for i in (t.alt_ids or ((t.external_id,) if t.external_id else ()))})
    known: dict[str, Transaction] = {}
    if ids:
        # Já vistos (inclusive apagados pela pessoa): não voltam. Pelo id do banco ou do Pluggy.
        for t in await session.scalars(select(Transaction).where(
                Transaction.account_id == account.id, Transaction.external_id.in_(ids))):
            known[t.external_id] = t  # type: ignore[index]
    # Do Open Finance, ainda ativos, que não vieram desta vez: no cartão, o banco recria o
    # lançamento (outro id, às vezes outra data) quando a compra pendente é confirmada.
    vanished = await _vanished(session, account.id, start, today, set(ids))
    active = await imports._active_hashes(session, account.workspace_id, hashes)
    # O mesmo lançamento já pode existir vindo do extrato (ou lançado à mão) com 1–3 dias de
    # diferença: o extrato usa a data da compra; o Open Finance, às vezes, a do lançamento.
    pool = await _others(session, account.id, start, today) if txs else []
    by_hash = {t.dedup_hash: t for t in pool if t.dedup_hash}
    for h in active:
        if h in by_hash:
            pool.remove(by_hash[h])

    # Parcela de compra já categorizada: mantém a categoria das parcelas anteriores.
    same_purchase = {id(t): c for t, c in zip(txs, await installments.categories_for(session, account.id, txs),
                                               strict=True)}
    items: list[ImportItem] = []
    for tx, h in zip(txs, hashes, strict=True):
        same = next((known[i] for i in (tx.alt_ids or (tx.external_id,)) if i in known), None)
        if same is not None:
            if same.deleted_at is None:
                await _refresh(session, same, tx)  # pendente que foi confirmado: valor/data podem mudar
            if tx.external_id and same.external_id != tx.external_id:
                same.external_id = tx.external_id  # passa a guardar o id do banco, que não muda
            continue
        if h in active:
            continue
        restated = _take(vanished, tx.amount, tx.date, tx.installment_no, tx.installment_total)
        if restated is not None:
            restated.external_id = tx.external_id
            await _refresh(session, restated, tx)
            continue
        twin = _take(pool, tx.amount, tx.date, tx.installment_no, tx.installment_total)
        if twin is not None:
            if twin.external_id is None and tx.external_id:
                twin.external_id = tx.external_id  # da próxima vez, reconhece pelo id
            continue
        suggestion = categorization.suggest(book, tx.description, tx.kind, tx.category_hint) \
            if tx.kind in CATEGORIZED else None
        if same_purchase.get(id(tx)) is not None:
            suggestion = categorization.Suggestion(same_purchase[id(tx)], installments.SOURCE, 1.0)
        items.append(ImportItem(
            dedup_hash=h, date=tx.date, description=tx.description or "Lançamento", amount=tx.amount, kind=tx.kind,
            category_id=suggestion.category_id if suggestion else None,
            suggested_category_id=suggestion.category_id if suggestion else None,
            suggestion_source=suggestion.source if suggestion else None,
            installment_no=tx.installment_no, installment_total=tx.installment_total,
            external_id=tx.external_id,
        ))

    if items:
        stamp = f"pluggy|{link.id}|{dt.datetime.now(dt.UTC).isoformat()}"
        await imports.commit(session, ctx, ImportCommitIn(
            account_id=account.id, institution=account.institution, statement_kind=statement_kind,
            file_format="pluggy", file_sha256=hashlib.sha256(stamp.encode()).hexdigest(),
            period_start=start, period_end=today, items=items,
        ))

    if raw_account:
        if link.type == "BANK":
            balance = _decimal(raw_account.get("balance"))
            if balance is not None:
                # Uma única foto do Pluggy por conta: a mais recente (evita "diferenças" falsas no meio do dia).
                await session.execute(delete(AccountBalance).where(AccountBalance.account_id == account.id,
                                                                   AccountBalance.source == "pluggy"))
                session.add(AccountBalance(account_id=account.id, date=today, amount=balance, source="pluggy",
                                           created_by=ctx.user.id))
        else:
            limit = _decimal((raw_account.get("creditData") or {}).get("creditLimit"))
            if limit is not None and limit > 0:
                account.card_limit = limit
    await reconcile(session, account.id)
    link.synced_until = today
    link.last_imported = len(items)
    await session.flush()
    return len(items)


async def sync(session: AsyncSession, ctx: WorkspaceContext, auto: bool) -> SyncOut:
    if await _connection(session, ctx) is None:
        return SyncOut(ran=False, message="Sem conexão com o Open Finance.")
    conn = await _connection(session, ctx, lock=True)
    if conn is None:
        return SyncOut(ran=False, message="Já existe uma sincronização em andamento.")
    today = convert.today_brt()
    now = dt.datetime.now(dt.UTC)
    if auto and conn.last_sync_day == today:
        return SyncOut(ran=False, message="Já sincronizado hoje.")
    if auto and conn.status in ("expired", "invalid"):
        return SyncOut(ran=False, message=conn.last_error or "Credencial precisa ser atualizada.")
    if not auto and conn.last_sync_at and now - conn.last_sync_at < MANUAL_COOLDOWN:
        raise TooManyRequests("Acabou de sincronizar. Tente de novo em alguns minutos.")

    links = list(await session.scalars(select(PluggyAccount).where(PluggyAccount.connection_id == conn.id)))
    items = list(await session.scalars(select(PluggyItem).where(PluggyItem.connection_id == conn.id)))
    owner = await session.get(User, ctx.user.id)
    book = await categorization.load_book(session, ctx.workspace.id)
    result: list[SyncAccountOut] = []
    total = 0
    try:
        async with _session(conn) as pluggy:
            raw_accounts: dict[str, dict] = {}
            for item in items:
                for acc in await _refresh_item(session, conn, pluggy, item.item_id):
                    raw_accounts[str(acc.get("id"))] = acc
            links = list(await session.scalars(select(PluggyAccount).where(PluggyAccount.connection_id == conn.id)))
            for link in links:
                if link.ignored or link.account_id is None:
                    continue
                account = await session.get(FinancialAccount, link.account_id)
                if account is None or account.archived_at is not None \
                        or not await is_visible(session, ctx.workspace.id, account.id):
                    continue
                holder_user = await session.get(User, account.owner_id) if account.owner_id else owner
                count = await _sync_account(session, ctx, pluggy, link, account,
                                            raw_accounts.get(link.pluggy_account_id),
                                            holder_user.name if holder_user else None, book)
                total += count
                result.append(SyncAccountOut(name=account.name, imported=count))
    except PluggyError as exc:
        conn.status = exc.code if exc.code in ("expired", "invalid") else "error"
        conn.last_error = str(exc)[:300]
        await session.flush()
        if auto:
            return SyncOut(ran=False, message=str(exc), imported=total, accounts=result)
        raise _to_input(exc) from None

    pending = sum(1 for link in links if link.account_id is None and not link.ignored)
    conn.status, conn.last_error = "ok", None
    if result:  # só conta como "sincronizado hoje" se alguma conta recebeu lançamentos
        conn.last_sync_at, conn.last_sync_day = now, today
    await session.flush()
    if not result:
        message = "Escolha em qual conta do Porquinho entra cada conta do banco." if pending \
            else "Nenhuma conta para sincronizar."
    elif total:
        message = f"{total} lançamento{'s' if total != 1 else ''} novo{'s' if total != 1 else ''}."
    else:
        message = "Tudo em dia: nenhum lançamento novo."
    return SyncOut(ran=True, message=message, imported=total, accounts=result, pending_accounts=pending)
