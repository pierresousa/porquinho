"""Carteiras cripto: sincronização on-chain, preço médio e posição.

Preço médio (custo médio ponderado, como na declaração de IR):
- entrada: soma quantidade × cotação do dia;
- saída ou taxa: reduz a quantidade e o custo na mesma proporção (o preço médio não muda);
- transferência entre carteiras cadastradas no mesmo espaço (mesmo hash saindo de uma e
  entrando em outra) não é compra nem venda — só a taxa conta.
"""

import datetime as dt
import uuid
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.crypto import pricing
from app.modules.crypto.chains import (
    BTC_ADDRESS,
    CHAINS,
    EVM_ADDRESS,
    IMITATED_SYMBOLS,
    chain_status,
    evm_sources,
    validate_address,
)
from app.modules.crypto.http import ProviderError, new_client
from app.modules.crypto.models import CryptoMovement, CryptoPeriod, CryptoWallet
from app.modules.crypto.providers import bitcoin, evm
from app.modules.crypto import taxes
from app.modules.crypto.xpub import is_xpub
from app.modules.crypto.schemas import (
    AddressIn,
    AddressOut,
    AssetPosition,
    ChainCheck,
    ChainOut,
    CryptoWarning,
    PeriodAsset,
    CryptoSaleOut,
    CryptoTaxMonth,
    PeriodOut,
    SavedPeriodIn,
    SavedPeriodOut,
    PortfolioOut,
    RealizedAsset,
    SyncOut,
    WalletBalance,
    WalletIn,
    WalletOut,
)
from app.shared.errors import Conflict, InvalidInput, NotFound
from app.shared.numbers import clean

ZERO = Decimal("0")
CENT = Decimal("0.01")
PRICE_Q = Decimal("0.00000001")
QTY_TOLERANCE = Decimal("0.000001")


def list_chains() -> list[ChainOut]:
    out = []
    for chain in CHAINS.values():
        available, note = chain_status(chain)
        out.append(ChainOut(key=chain.key, name=chain.name, native_symbol=chain.native_symbol,
                            available=available, note=note))
    return out


async def get_wallet(session: AsyncSession, workspace_id: uuid.UUID, wallet_id: uuid.UUID) -> CryptoWallet:
    wallet = await session.scalar(
        select(CryptoWallet).where(CryptoWallet.id == wallet_id, CryptoWallet.workspace_id == workspace_id)
    )
    if wallet is None:
        raise NotFound("Carteira não encontrada.")
    return wallet


async def create_wallet(session: AsyncSession, workspace_id: uuid.UUID, user_id: uuid.UUID, data: WalletIn) -> CryptoWallet:
    chain = CHAINS.get(data.chain)
    if chain is None:
        raise InvalidInput("Rede não suportada.")
    try:
        address = validate_address(chain, data.address)
    except ValueError as exc:
        raise InvalidInput(str(exc)) from None
    exists = await session.scalar(
        select(CryptoWallet.id).where(
            CryptoWallet.workspace_id == workspace_id, CryptoWallet.chain == chain.key, CryptoWallet.address == address
        )
    )
    if exists:
        raise Conflict("Esta carteira já está cadastrada nesta rede.")
    wallet = CryptoWallet(
        workspace_id=workspace_id, chain=chain.key, address=address, label=data.label or None, created_by=user_id,
        created_at=dt.datetime.now(dt.UTC),
    )
    session.add(wallet)
    await session.flush()
    return wallet


async def _fill_prices(session: AsyncSession, client, wallet_id: uuid.UUID) -> None:
    rows = list(
        await session.scalars(
            select(CryptoMovement).where(
                CryptoMovement.wallet_id == wallet_id,
                CryptoMovement.price_usd.is_(None),
                CryptoMovement.price_symbol.is_not(None),
            )
        )
    )
    if not rows:
        return
    by_symbol: dict[str, set[dt.date]] = defaultdict(set)
    for m in rows:
        by_symbol[m.price_symbol].add(m.occurred_at.astimezone(dt.UTC).date())
    usd = {s: await pricing.daily_usd(session, client, s, days) for s, days in by_symbol.items()}
    fx = await pricing.usd_brl(session, client, {d for days in by_symbol.values() for d in days})
    for m in rows:
        day = m.occurred_at.astimezone(dt.UTC).date()
        price = usd.get(m.price_symbol, {}).get(day)
        rate = fx.get(day)
        if price is not None and rate is not None:
            m.price_usd = Decimal(price).quantize(PRICE_Q)
            m.price_brl = (Decimal(price) * rate).quantize(PRICE_Q)
    await session.flush()


async def _reclassify(session: AsyncSession, wallet_id: uuid.UUID, chain) -> None:
    """Tokens que passaram a ser reconhecidos (ex.: WBTC na Arbitrum) ganham cotação retroativamente."""
    if not chain.tokens:
        return
    rows = await session.scalars(
        select(CryptoMovement).where(
            CryptoMovement.wallet_id == wallet_id,
            CryptoMovement.price_symbol.is_(None),
            CryptoMovement.contract.in_(list(chain.tokens)),
        )
    )
    for m in rows:
        token = chain.tokens[m.contract]
        m.asset, m.price_symbol = token.symbol, token.price_symbol
    await session.flush()


async def sync_wallet(session: AsyncSession, wallet: CryptoWallet) -> SyncOut:
    chain = CHAINS[wallet.chain]
    now = dt.datetime.now(dt.UTC)
    async with new_client() as client:
        try:
            if chain.kind == "bitcoin":
                if is_xpub(wallet.address):
                    result = await bitcoin.fetch_xpub(client, wallet.address)
                else:
                    result = await bitcoin.fetch(client, wallet.address, wallet.sync_cursor)
            else:
                result = await evm.fetch(client, chain, wallet.address, wallet.sync_cursor)
        except ProviderError as exc:
            wallet.last_synced_at = now
            wallet.last_sync_error = str(exc)[:300]
            await session.flush()
            return SyncOut(ok=False, new_movements=0, error=wallet.last_sync_error)

        inserted = 0
        if result.movements:
            stmt = pg_insert(CryptoMovement).values(
                [
                    {
                        "id": uuid.uuid4(),
                        "wallet_id": wallet.id,
                        "tx_hash": m.tx_hash,
                        "position": m.position,
                        "occurred_at": m.occurred_at,
                        "asset": m.asset,
                        "contract": m.contract,
                        "price_symbol": m.price_symbol,
                        "direction": m.direction,
                        "quantity": m.quantity,
                        "counterparty": (m.counterparty or "")[:100] or None,
                    }
                    for m in result.movements
                ]
            ).on_conflict_do_nothing(constraint="uq_crypto_movements_identity")
            inserted = (await session.execute(stmt)).rowcount or 0

        await _reclassify(session, wallet.id, chain)
        await _fill_prices(session, client, wallet.id)

    wallet.sync_cursor = result.cursor
    wallet.reported_native_balance = result.native_balance
    wallet.last_synced_at = now
    wallet.last_sync_error = None
    await session.flush()
    return SyncOut(ok=True, new_movements=inserted, error=None)


STALE_AFTER = dt.timedelta(hours=1)


async def sync_stale(session: AsyncSession, workspace_id: uuid.UUID) -> int:
    """Sincroniza só quando o usuário abre a aba: carteiras lidas há mais de 1 hora."""
    limit = dt.datetime.now(dt.UTC) - STALE_AFTER
    wallets = list(
        await session.scalars(
            select(CryptoWallet).where(
                CryptoWallet.workspace_id == workspace_id,
                or_(CryptoWallet.last_synced_at.is_(None), CryptoWallet.last_synced_at < limit),
            )
        )
    )
    for wallet in wallets:
        await sync_wallet(session, wallet)
        await session.commit()
    return len(wallets)


# --------------------------------------------------------------- posição


def _round(value: Decimal | None, q: Decimal = CENT) -> Decimal | None:
    return value.quantize(q) if value is not None else None


def _clean(qty: Decimal) -> Decimal:
    """Remove zeros à direita sem virar notação científica (100 e não 1E+2)."""
    return clean(qty)


def _lookalike(candidate: str, known: set[str]) -> str | None:
    """Envenenamento de endereço: mesmo começo e fim de um endereço conhecido, mas diferente."""
    if not candidate.startswith("0x") or candidate in known:
        return None
    for k in known:
        if k != candidate and k[:6] == candidate[:6] and k[-4:] == candidate[-4:]:
            return k
    return None


def _entry_cost(m: CryptoMovement) -> tuple[Decimal | None, Decimal | None]:
    """Custo total de uma entrada: o que você informou ou, na falta, a cotação do dia."""
    if m.cost_brl is not None and m.cost_usd is not None:
        return m.cost_usd, m.cost_brl
    if m.price_usd is None or m.price_brl is None:
        return None, None
    return m.quantity * m.price_usd, m.quantity * m.price_brl


async def list_entries(session: AsyncSession, workspace_id: uuid.UUID, asset: str) -> list[CryptoMovement]:
    return list(await session.scalars(
        select(CryptoMovement)
        .join(CryptoWallet, CryptoWallet.id == CryptoMovement.wallet_id)
        .where(CryptoWallet.workspace_id == workspace_id, CryptoMovement.asset == asset,
               CryptoMovement.direction == "in")
        .order_by(CryptoMovement.occurred_at.desc())
        .limit(300)
    ))


async def set_entry_cost(
    session: AsyncSession, workspace_id: uuid.UUID, movement_id: uuid.UUID, cost_brl: Decimal | None,
    cost_usd: Decimal | None,
) -> None:
    m = await session.scalar(
        select(CryptoMovement).join(CryptoWallet, CryptoWallet.id == CryptoMovement.wallet_id)
        .where(CryptoMovement.id == movement_id, CryptoWallet.workspace_id == workspace_id)
    )
    if m is None or m.direction != "in":
        raise NotFound("Entrada não encontrada.")
    if cost_brl is None:
        m.cost_brl = m.cost_usd = None
    else:
        if cost_usd is None:
            # Converte pelo dólar do dia da entrada (a mesma PTAX usada nas cotações).
            if not m.price_brl or not m.price_usd:
                raise InvalidInput("Informe também o valor em US$: ainda não há cotação para esse dia.")
            cost_usd = (cost_brl * m.price_usd / m.price_brl).quantize(Decimal("0.01"))
        m.cost_brl, m.cost_usd = cost_brl, cost_usd
    await session.flush()


def _sold_vs_bought(st: dict) -> dict:
    avg_buy_brl = st["brl"] / st["qty"] if st["complete"] and st["qty"] > 0 else None
    avg_buy_usd = st["usd"] / st["qty"] if st["complete"] and st["qty"] > 0 else None
    sold_brl = st["sold_brl"] / st["sold_qty_brl"] if st["sold_qty_brl"] > 0 else None
    sold_usd = st["sold_usd"] / st["sold_qty_usd"] if st["sold_qty_usd"] > 0 else None
    diff_brl = sold_brl - avg_buy_brl if sold_brl is not None and avg_buy_brl is not None else None
    diff_usd = sold_usd - avg_buy_usd if sold_usd is not None and avg_buy_usd is not None else None
    cost_brl = avg_buy_brl * st["sold_qty_brl"] if avg_buy_brl is not None and st["sold_qty_brl"] > 0 else None
    cost_usd = avg_buy_usd * st["sold_qty_usd"] if avg_buy_usd is not None and st["sold_qty_usd"] > 0 else None
    return {
        "sold_cost_brl": _round(cost_brl),
        "sold_cost_usd": _round(cost_usd),
        "profit_brl": _round(st["sold_brl"] - cost_brl) if cost_brl is not None else None,
        "profit_usd": _round(st["sold_usd"] - cost_usd) if cost_usd is not None else None,
        "sold_average_brl": _round(sold_brl),
        "sold_average_usd": _round(sold_usd),
        "difference_brl": _round(diff_brl),
        "difference_usd": _round(diff_usd),
        "difference_pct": (diff_brl / avg_buy_brl).quantize(Decimal("0.0001"))
        if diff_brl is not None and avg_buy_brl else None,
    }


def _period_assets(movements, priced_asset, suspicious, internal, start: dt.date, end: dt.date) -> list[PeriodAsset]:
    """Compras (entradas) e saídas só dentro do período; o preço médio ignora o que havia antes."""
    stats: dict[str, dict] = defaultdict(
        lambda: {"buys": 0, "qty": ZERO, "brl": ZERO, "usd": ZERO, "sold": ZERO, "sold_brl": ZERO,
                 "sold_usd": ZERO, "sold_qty_brl": ZERO, "sold_qty_usd": ZERO, "complete": True}
    )
    for m in movements:
        day = m.occurred_at.astimezone(dt.UTC).date()
        if not (start <= day <= end) or priced_asset.get(m.asset) is None or m.id in suspicious:
            continue
        if m.direction not in ("in", "out") or (m.tx_hash, m.asset) in internal:
            continue
        st = stats[m.asset]
        if m.direction == "in":
            st["buys"] += 1
            st["qty"] += m.quantity
            cost_usd, cost_brl = _entry_cost(m)
            if cost_brl is not None and cost_usd is not None:
                st["brl"] += cost_brl
                st["usd"] += cost_usd
            else:
                st["complete"] = False
        else:
            st["sold"] += m.quantity
            # Vale o que a pessoa informou ter recebido; senão, a cotação do dia.
            received = m.proceeds_brl if m.proceeds_brl is not None else (
                m.quantity * m.price_brl if m.price_brl is not None else None)
            if received is not None:
                st["sold_brl"] += received
                st["sold_qty_brl"] += m.quantity
            if m.price_usd is not None:
                st["sold_usd"] += m.quantity * m.price_usd
                st["sold_qty_usd"] += m.quantity
    return sorted(
        (
            PeriodAsset(
                asset=a,
                buys=st["buys"],
                bought_quantity=_clean(st["qty"]),
                bought_brl=_round(st["brl"]) if st["complete"] else None,
                bought_usd=_round(st["usd"]) if st["complete"] else None,
                average_brl=_round(st["brl"] / st["qty"]) if st["complete"] and st["qty"] > 0 else None,
                average_usd=_round(st["usd"] / st["qty"]) if st["complete"] and st["qty"] > 0 else None,
                sold_quantity=_clean(st["sold"]),
                sold_brl=_round(st["sold_brl"]),
                sold_usd=_round(st["sold_usd"]),
                complete=st["complete"],
                **_sold_vs_bought(st),
            )
            for a, st in stats.items()
        ),
        key=lambda p: p.bought_brl or ZERO,
        reverse=True,
    )


async def save_period(session: AsyncSession, workspace_id: uuid.UUID, user_id: uuid.UUID, data: SavedPeriodIn) -> CryptoPeriod:
    period = CryptoPeriod(workspace_id=workspace_id, created_by=user_id, **data.model_dump())
    session.add(period)
    await session.flush()
    return period


async def _get_period(session: AsyncSession, workspace_id: uuid.UUID, period_id: uuid.UUID) -> CryptoPeriod:
    period = await session.get(CryptoPeriod, period_id)
    if period is None or period.workspace_id != workspace_id:
        raise NotFound("Período não encontrado.")
    return period


async def update_period(session: AsyncSession, workspace_id: uuid.UUID, period_id: uuid.UUID, data: SavedPeriodIn) -> None:
    period = await _get_period(session, workspace_id, period_id)
    period.name, period.date_from, period.date_to = data.name, data.date_from, data.date_to
    await session.flush()


async def delete_period(session: AsyncSession, workspace_id: uuid.UUID, period_id: uuid.UUID) -> None:
    await session.delete(await _get_period(session, workspace_id, period_id))
    await session.flush()


async def portfolio(
    session: AsyncSession,
    workspace_id: uuid.UUID,
    date_from: dt.date | None = None,
    date_to: dt.date | None = None,
    until: dt.date | None = None,
) -> PortfolioOut:
    """``until``: posição e custo como estavam no fim desse dia (usado no Imposto de Renda)."""
    wallets = list(
        await session.scalars(
            select(CryptoWallet).where(CryptoWallet.workspace_id == workspace_id).order_by(CryptoWallet.created_at)
        )
    )
    movements = list(
        await session.scalars(
            select(CryptoMovement)
            .join(CryptoWallet, CryptoWallet.id == CryptoMovement.wallet_id)
            .where(
                CryptoWallet.workspace_id == workspace_id,
                *([CryptoMovement.occurred_at < dt.datetime.combine(until + dt.timedelta(days=1), dt.time(), dt.UTC)]
                  if until else []),
            )
            .order_by(CryptoMovement.occurred_at, CryptoMovement.tx_hash, CryptoMovement.position)
        )
    )

    # Transferências entre carteiras próprias: mesmo hash/ativo saindo de uma e entrando em outra.
    flows: dict[tuple[str, str], dict[str, set]] = defaultdict(lambda: {"in": set(), "out": set()})
    for m in movements:
        if m.direction in ("in", "out"):
            flows[(m.tx_hash, m.asset)][m.direction].add(m.wallet_id)
    internal = {k for k, v in flows.items() if v["in"] and v["out"] and (v["in"] | v["out"]) != v["in"] & v["out"]}

    # Golpes: endereço "parecido" (address poisoning) e token com nome de moeda famosa mas contrato falso.
    chain_of = {w.id: w.chain for w in wallets}
    own = {w.address for w in wallets}
    known: dict[uuid.UUID, set[str]] = defaultdict(set)
    for m in movements:
        # Endereços para onde VOCÊ enviou: são os que o golpista tenta imitar.
        if m.direction == "out" and m.counterparty and m.price_symbol and m.quantity > 0:
            known[m.wallet_id].add(m.counterparty)
    suspicious: set[uuid.UUID] = set()
    warnings: list[CryptoWarning] = []
    seen_fake: set[tuple[str, str]] = set()
    for m in movements:
        if m.direction == "fee":
            continue
        trusted = (known[m.wallet_id] | own) - {m.counterparty}
        resembles = _lookalike(m.counterparty or "", trusted) if m.counterparty else None
        if resembles:
            suspicious.add(m.id)
            warnings.append(CryptoWarning(
                kind="lookalike_address", chain=chain_of[m.wallet_id], tx_hash=m.tx_hash,
                date=m.occurred_at.date(), asset=m.asset, counterparty=m.counterparty, resembles=resembles,
                message="Endereço parecido com um que você usa (golpe de envenenamento de endereço). "
                        "Nunca copie endereços do histórico.",
            ))
        if m.price_symbol is None and m.asset.upper() in IMITATED_SYMBOLS and (m.wallet_id, m.contract or "") not in seen_fake:
            seen_fake.add((m.wallet_id, m.contract or ""))
            warnings.append(CryptoWarning(
                kind="fake_token", chain=chain_of[m.wallet_id], tx_hash=m.tx_hash, date=m.occurred_at.date(),
                asset=m.asset, counterparty=m.contract, resembles=None,
                message=f"Token “{m.asset}” com contrato desconhecido — provável falsificação. Não interaja com ele.",
            ))

    # Saldos por carteira.
    per_wallet: dict[uuid.UUID, dict[str, Decimal]] = defaultdict(lambda: defaultdict(lambda: ZERO))
    priced_asset: dict[str, str | None] = {}
    for m in movements:
        sign = 1 if m.direction == "in" else -1
        per_wallet[m.wallet_id][m.asset] += sign * m.quantity
        if m.price_symbol:
            priced_asset[m.asset] = m.price_symbol
        else:
            priced_asset.setdefault(m.asset, None)

    # Custo médio por ativo. Cada saída para terceiros é uma alienação (venda, troca ou pagamento):
    # ganho = valor no dia − custo médio da parte que saiu.
    state: dict[str, dict] = defaultdict(lambda: {"qty": ZERO, "usd": ZERO, "brl": ZERO, "complete": True})
    sales: list[taxes.Sale] = []
    for m in movements:
        if priced_asset.get(m.asset) is None:
            continue
        s = state[m.asset]
        if m.direction in ("in", "out") and (m.tx_hash, m.asset) in internal:
            continue
        if m.id in suspicious:
            continue
        if m.direction == "in":
            s["qty"] += m.quantity
            cost_usd, cost_brl = _entry_cost(m)
            if cost_usd is not None and cost_brl is not None:
                s["usd"] += cost_usd
                s["brl"] += cost_brl
            else:
                s["complete"] = False
        else:
            cost_out = None
            if s["qty"] > 0:
                ratio = min(m.quantity / s["qty"], Decimal(1))
                cost_out = s["brl"] * ratio if s["complete"] else None
                s["usd"] -= s["usd"] * ratio
                s["brl"] -= s["brl"] * ratio
            if m.direction == "out" and not m.not_sale:
                market = m.quantity * m.price_brl if m.price_brl is not None else None
                sales.append(taxes.Sale(
                    movement_id=m.id, when=m.occurred_at, asset=m.asset, quantity=m.quantity,
                    proceeds=m.proceeds_brl if m.proceeds_brl is not None else market, cost=cost_out,
                    counterparty=m.counterparty, informed=m.proceeds_brl is not None,
                ))
            s["qty"] -= m.quantity
            if s["qty"] < 0:  # histórico incompleto
                s["qty"], s["usd"], s["brl"], s["complete"] = ZERO, ZERO, ZERO, False

    symbols = {sym for sym in priced_asset.values() if sym}
    async with new_client() as client:
        quotes = await pricing.current_prices(client, symbols, session) if symbols else {}

    assets: list[AssetPosition] = []
    for asset, s in state.items():
        qty = s["qty"]
        if qty <= QTY_TOLERANCE:
            continue
        symbol = priced_asset[asset]
        price_usd, price_brl = quotes.get(symbol, (None, None))
        value = qty * price_brl if price_brl is not None else None
        value_usd = qty * price_usd if price_usd is not None else None
        cost_brl = s["brl"] if s["complete"] else None
        cost_usd = s["usd"] if s["complete"] else None
        pnl = value - cost_brl if value is not None and cost_brl is not None else None
        pnl_usd = value_usd - cost_usd if value_usd is not None and cost_usd is not None else None
        assets.append(
            AssetPosition(
                asset=asset,
                price_symbol=symbol,
                quantity=_clean(qty),
                average_cost_usd=_round(s["usd"] / qty) if s["complete"] else None,
                average_cost_brl=_round(s["brl"] / qty) if s["complete"] else None,
                cost_basis_brl=_round(cost_brl),
                price_usd=_round(price_usd),
                price_brl=_round(price_brl),
                value_brl=_round(value),
                pnl_brl=_round(pnl),
                pnl_pct=(pnl / cost_brl).quantize(Decimal("0.0001")) if pnl is not None and cost_brl else None,
                cost_complete=s["complete"],
                cost_basis_usd=_round(cost_usd),
                value_usd=_round(value_usd),
                pnl_usd=_round(pnl_usd),
                pnl_pct_usd=(pnl_usd / cost_usd).quantize(Decimal("0.0001")) if pnl_usd is not None and cost_usd else None,
            )
        )
    assets.sort(key=lambda a: a.value_brl or ZERO, reverse=True)

    other_tokens = len(
        {a for w in per_wallet.values() for a, q in w.items() if priced_asset.get(a) is None and q > QTY_TOLERANCE}
    )

    wallet_out: list[WalletOut] = []
    for w in wallets:
        chain = CHAINS[w.chain]
        balances = []
        total = ZERO
        total_usd = ZERO
        for asset, qty in sorted(per_wallet.get(w.id, {}).items()):
            if qty <= QTY_TOLERANCE:
                continue
            symbol = priced_asset.get(asset)
            usd_price, price = quotes.get(symbol, (None, None)) if symbol else (None, None)
            value = qty * price if price is not None else None
            value_usd = qty * usd_price if usd_price is not None else None
            if value is not None:
                total += value
            if value_usd is not None:
                total_usd += value_usd
            balances.append(WalletBalance(asset=asset, quantity=_clean(qty), value_brl=_round(value),
                                          value_usd=_round(value_usd), priced=symbol is not None))
        native_calc = per_wallet.get(w.id, {}).get(chain.native_symbol, ZERO)
        mismatch = (
            w.reported_native_balance is not None
            and abs(native_calc - w.reported_native_balance) > max(Decimal("0.0001"), w.reported_native_balance * Decimal("0.01"))
        )
        wallet_out.append(
            WalletOut(
                id=w.id, chain=w.chain, chain_name=chain.name, address=w.address, label=w.label,
                explorer_url=f"{chain.explorer}{w.address}", last_synced_at=w.last_synced_at,
                last_sync_error=w.last_sync_error, balances=balances, value_brl=_round(total),
                value_usd=_round(total_usd),
                reported_native_balance=_clean(w.reported_native_balance) if w.reported_native_balance is not None else None,
                native_mismatch=mismatch,
            )
        )

    def period_assets(start: dt.date, end: dt.date) -> list[PeriodAsset]:
        return _period_assets(movements, priced_asset, suspicious, internal, start, end)

    period = None
    if date_from or date_to:
        start = date_from or dt.date(2009, 1, 1)
        end = date_to or dt.date.today()
        period = PeriodOut(date_from=start, date_to=end, assets=period_assets(start, end))

    saved = await session.scalars(
        select(CryptoPeriod).where(CryptoPeriod.workspace_id == workspace_id).order_by(CryptoPeriod.date_from.desc())
    )
    today = dt.date.today()
    saved_periods = [
        SavedPeriodOut(
            id=p.id, name=p.name, date_from=p.date_from, date_to=p.date_to or today, ongoing=p.date_to is None,
            assets=period_assets(p.date_from, p.date_to or today),
        )
        for p in saved
    ]

    value_total = sum((a.value_brl or ZERO for a in assets), ZERO)
    cost_total = sum((a.cost_basis_brl or ZERO for a in assets if a.value_brl is not None), ZERO)
    value_total_usd = sum((a.value_usd or ZERO for a in assets), ZERO)
    cost_total_usd = sum((a.cost_basis_usd or ZERO for a in assets if a.value_usd is not None), ZERO)
    return PortfolioOut(
        assets=assets,
        other_tokens=other_tokens,
        wallets=wallet_out,
        value_brl=_round(value_total),
        cost_brl=_round(cost_total),
        pnl_brl=_round(value_total - cost_total),
        value_usd=_round(value_total_usd),
        cost_usd=_round(cost_total_usd),
        pnl_usd=_round(value_total_usd - cost_total_usd),
        prices_available=bool(quotes) or not symbols,
        period=period,
        saved_periods=saved_periods,
        warnings=sorted(warnings, key=lambda w: w.date, reverse=True)[:50],
        tax_months=[CryptoTaxMonth(**vars(t)) for t in taxes.months(sales)],
        sales=[_sale_out(x) for x in sales],
        realized=_realized(sales),
    )


async def delete_wallet(session: AsyncSession, wallet: CryptoWallet) -> None:
    await session.delete(wallet)
    await session.flush()


async def reset_cursor(session: AsyncSession, wallet: CryptoWallet) -> None:
    """Força reler todo o histórico na próxima sincronização."""
    await session.execute(update(CryptoWallet).where(CryptoWallet.id == wallet.id).values(sync_cursor=None))


# ------------------------------------------------- endereço em todas as redes


async def add_address(session: AsyncSession, workspace_id: uuid.UUID, user_id: uuid.UUID, data: AddressIn) -> tuple[AddressOut, list[CryptoWallet]]:
    """Procura o endereço em todas as redes suportadas e cadastra onde houver movimentação."""
    raw = data.address.strip()
    registered = {
        w.chain
        for w in await session.scalars(
            select(CryptoWallet).where(
                CryptoWallet.workspace_id == workspace_id,
                CryptoWallet.address.in_([raw, raw.lower()]),
            )
        )
    }
    checks: list[ChainCheck] = []
    targets: list[str] = []
    lowered = raw.lower()
    if BTC_ADDRESS.match(lowered if lowered.startswith("bc1") else raw) or is_xpub(raw):
        chain = CHAINS["bitcoin"]
        address = validate_address(chain, raw)
        if "bitcoin" in registered:
            checks.append(ChainCheck(chain="bitcoin", name=chain.name, status="already"))
        else:
            checks.append(ChainCheck(chain="bitcoin", name=chain.name, status="found"))
            targets.append("bitcoin")
    elif EVM_ADDRESS.match(raw):
        address = lowered
        async with new_client() as client:
            for chain in CHAINS.values():
                if chain.kind != "evm":
                    continue
                if chain.key in registered:
                    checks.append(ChainCheck(chain=chain.key, name=chain.name, status="already"))
                    continue
                if not evm_sources(chain):
                    checks.append(ChainCheck(chain=chain.key, name=chain.name, status="unavailable",
                                             error=chain_status(chain)[1]))
                    continue
                try:
                    active = await evm.has_activity(client, chain, address)
                except ProviderError as exc:
                    checks.append(ChainCheck(chain=chain.key, name=chain.name, status="error", error=str(exc)[:200]))
                    continue
                checks.append(ChainCheck(chain=chain.key, name=chain.name, status="found" if active else "empty"))
                if active:
                    targets.append(chain.key)
        if not targets and not registered:
            # Endereço novo, sem movimentação: acompanha no Ethereum (se disponível) para não perder o cadastro.
            fallback = next((c for c in ("ethereum", "base") if evm_sources(CHAINS[c])), None)
            if fallback:
                targets.append(fallback)
    else:
        raise InvalidInput(
            "Endereço não reconhecido. Use um endereço Bitcoin (bc1…, 1…, 3…), a chave pública xpub/ypub/zpub "
            "da carteira ou um endereço EVM (0x… com 42 caracteres)."
        )

    created = []
    for key in targets:
        wallet = CryptoWallet(
            workspace_id=workspace_id, chain=key, address=address, label=data.label or None, created_by=user_id,
            created_at=dt.datetime.now(dt.UTC),
        )
        session.add(wallet)
        created.append(wallet)
    await session.flush()
    out = AddressOut(address=address, checks=checks, added=[w.chain for w in created], sync_errors={}, new_movements=0)
    return out, created


def _unit(total: Decimal | None, qty: Decimal) -> Decimal | None:
    return _round(total / qty) if total is not None and qty > 0 else None


def _sale_out(x: taxes.Sale) -> CryptoSaleOut:
    return CryptoSaleOut(
        movement_id=x.movement_id, date=x.when, asset=x.asset, quantity=x.quantity,
        proceeds=_round(x.proceeds), cost=_round(x.cost), gain=_round(x.gain), counterparty=x.counterparty,
        informed=x.informed, sale_price_brl=_unit(x.proceeds, x.quantity), cost_price_brl=_unit(x.cost, x.quantity),
    )


def _realized(sales: list[taxes.Sale]) -> list[RealizedAsset]:
    """Lucro realizado por ativo: preço médio de venda × custo médio da parte vendida."""
    by_asset: dict[str, list[taxes.Sale]] = defaultdict(list)
    for x in sales:
        by_asset[x.asset].append(x)
    out = []
    for asset, items in by_asset.items():
        qty = sum((x.quantity for x in items), ZERO)
        known = [x for x in items if x.proceeds is not None and x.cost is not None]
        k_qty = sum((x.quantity for x in known), ZERO)
        proceeds = sum((x.proceeds for x in known), ZERO)  # type: ignore[misc]
        cost = sum((x.cost for x in known), ZERO)  # type: ignore[misc]
        out.append(RealizedAsset(
            asset=asset, sales=len(items), quantity=_clean(qty),
            average_sale_brl=_unit(proceeds, k_qty) if known else None,
            average_cost_brl=_unit(cost, k_qty) if known else None,
            proceeds_brl=_round(proceeds) if known else None, cost_brl=_round(cost) if known else None,
            gain_brl=_round(proceeds - cost) if known else None,
            gain_pct=((proceeds - cost) / cost).quantize(Decimal("0.0001")) if known and cost else None,
            complete=len(known) == len(items), last_sale=max(x.when for x in items).date(),
        ))
    out.sort(key=lambda r: r.last_sale, reverse=True)
    return out


async def set_proceeds(session: AsyncSession, workspace_id: uuid.UUID, movement_id: uuid.UUID,
                       value: Decimal | None) -> None:
    """Quanto a pessoa recebeu na venda (R$). ``None`` volta para o valor de mercado do dia."""
    m = await session.scalar(
        select(CryptoMovement).join(CryptoWallet, CryptoWallet.id == CryptoMovement.wallet_id)
        .where(CryptoMovement.id == movement_id, CryptoWallet.workspace_id == workspace_id)
    )
    if m is None or m.direction != "out":
        raise NotFound("Saída não encontrada.")
    m.proceeds_brl = value
    await session.flush()


async def set_not_sale(session: AsyncSession, workspace_id: uuid.UUID, movement_id: uuid.UUID, value: bool) -> None:
    m = await session.scalar(
        select(CryptoMovement).join(CryptoWallet, CryptoWallet.id == CryptoMovement.wallet_id)
        .where(CryptoMovement.id == movement_id, CryptoWallet.workspace_id == workspace_id)
    )
    if m is None or m.direction != "out":
        raise NotFound("Saída não encontrada.")
    m.not_sale = value
    await session.flush()
