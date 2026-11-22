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
from app.modules.crypto.chains import CHAINS, chain_status, validate_address
from app.modules.crypto.http import ProviderError, new_client
from app.modules.crypto.models import CryptoMovement, CryptoWallet
from app.modules.crypto.providers import bitcoin, evm
from app.modules.crypto.schemas import (
    AssetPosition,
    ChainOut,
    PortfolioOut,
    SyncOut,
    WalletBalance,
    WalletIn,
    WalletOut,
)
from app.shared.errors import Conflict, InvalidInput, NotFound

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


async def sync_wallet(session: AsyncSession, wallet: CryptoWallet) -> SyncOut:
    chain = CHAINS[wallet.chain]
    now = dt.datetime.now(dt.UTC)
    async with new_client() as client:
        try:
            if chain.kind == "bitcoin":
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
    normalized = qty.normalize()
    return normalized.quantize(Decimal(1)) if normalized.as_tuple().exponent > 0 else normalized


async def portfolio(session: AsyncSession, workspace_id: uuid.UUID) -> PortfolioOut:
    wallets = list(
        await session.scalars(
            select(CryptoWallet).where(CryptoWallet.workspace_id == workspace_id).order_by(CryptoWallet.created_at)
        )
    )
    movements = list(
        await session.scalars(
            select(CryptoMovement)
            .join(CryptoWallet, CryptoWallet.id == CryptoMovement.wallet_id)
            .where(CryptoWallet.workspace_id == workspace_id)
            .order_by(CryptoMovement.occurred_at, CryptoMovement.tx_hash, CryptoMovement.position)
        )
    )

    # Transferências entre carteiras próprias: mesmo hash/ativo saindo de uma e entrando em outra.
    flows: dict[tuple[str, str], dict[str, set]] = defaultdict(lambda: {"in": set(), "out": set()})
    for m in movements:
        if m.direction in ("in", "out"):
            flows[(m.tx_hash, m.asset)][m.direction].add(m.wallet_id)
    internal = {k for k, v in flows.items() if v["in"] and v["out"] and (v["in"] | v["out"]) != v["in"] & v["out"]}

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

    # Custo médio por ativo.
    state: dict[str, dict] = defaultdict(lambda: {"qty": ZERO, "usd": ZERO, "brl": ZERO, "complete": True})
    for m in movements:
        if priced_asset.get(m.asset) is None:
            continue
        s = state[m.asset]
        if m.direction in ("in", "out") and (m.tx_hash, m.asset) in internal:
            continue
        if m.direction == "in":
            s["qty"] += m.quantity
            if m.price_usd is not None and m.price_brl is not None:
                s["usd"] += m.quantity * m.price_usd
                s["brl"] += m.quantity * m.price_brl
            else:
                s["complete"] = False
        else:
            if s["qty"] > 0:
                ratio = min(m.quantity / s["qty"], Decimal(1))
                s["usd"] -= s["usd"] * ratio
                s["brl"] -= s["brl"] * ratio
            s["qty"] -= m.quantity
            if s["qty"] < 0:  # histórico incompleto
                s["qty"], s["usd"], s["brl"], s["complete"] = ZERO, ZERO, ZERO, False

    symbols = {sym for sym in priced_asset.values() if sym}
    async with new_client() as client:
        quotes = await pricing.current_prices(client, symbols) if symbols else {}

    assets: list[AssetPosition] = []
    for asset, s in state.items():
        qty = s["qty"]
        if qty <= QTY_TOLERANCE:
            continue
        symbol = priced_asset[asset]
        price_usd, price_brl = quotes.get(symbol, (None, None))
        value = qty * price_brl if price_brl is not None else None
        cost_brl = s["brl"] if s["complete"] else None
        pnl = value - cost_brl if value is not None and cost_brl is not None else None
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
        for asset, qty in sorted(per_wallet.get(w.id, {}).items()):
            if qty <= QTY_TOLERANCE:
                continue
            symbol = priced_asset.get(asset)
            price = quotes.get(symbol, (None, None))[1] if symbol else None
            value = qty * price if price is not None else None
            if value is not None:
                total += value
            balances.append(WalletBalance(asset=asset, quantity=_clean(qty), value_brl=_round(value), priced=symbol is not None))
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
                reported_native_balance=_clean(w.reported_native_balance) if w.reported_native_balance is not None else None,
                native_mismatch=mismatch,
            )
        )

    value_total = sum((a.value_brl or ZERO for a in assets), ZERO)
    cost_total = sum((a.cost_basis_brl or ZERO for a in assets if a.value_brl is not None), ZERO)
    return PortfolioOut(
        assets=assets,
        other_tokens=other_tokens,
        wallets=wallet_out,
        value_brl=_round(value_total),
        cost_brl=_round(cost_total),
        pnl_brl=_round(value_total - cost_total),
        prices_available=bool(quotes) or not symbols,
    )


async def delete_wallet(session: AsyncSession, wallet: CryptoWallet) -> None:
    await session.delete(wallet)
    await session.flush()


async def reset_cursor(session: AsyncSession, wallet: CryptoWallet) -> None:
    """Força reler todo o histórico na próxima sincronização."""
    await session.execute(update(CryptoWallet).where(CryptoWallet.id == wallet.id).values(sync_cursor=None))
