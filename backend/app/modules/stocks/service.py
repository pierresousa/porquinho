"""Carteira de ações, FIIs, ETFs e BDRs: posições, proventos e apuração mensal de IR."""

import calendar
import datetime as dt
import uuid
from collections import Counter
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import WorkspaceContext
from app.modules.stocks import b3, engine
from app.modules.stocks.engine import Trade, q
from app.modules.stocks.models import StockIncome, StockTrade
from app.modules.stocks.quotes import get_quotes
from app.modules.stocks.schemas import (
    AllocationOut,
    B3ImportOut,
    B3Row,
    IncomeIn,
    IncomeOut,
    PositionOut,
    QuoteOut,
    StocksOverview,
    TaxMonthOut,
    TradeIn,
    TradeOut,
)
from app.shared.errors import InvalidInput, NotFound
from app.shared.numbers import clean

ZERO = Decimal("0")
RATIO = Decimal("0.0001")
KNOWN_ETFS = {"BOVA11", "IVVB11", "SMAL11", "HASH11", "BOVV11", "DIVO11", "NASD11", "SPXI11", "XINA11", "GOLD11",
              "ECOO11", "FIND11", "MATB11", "BBSD11", "PIBB11", "QBTC11", "ETHE11", "WRLD11", "ACWI11", "B5P211",
              "IMAB11", "IRFM11", "FIXA11", "LFTS11"}
DISCLAIMER = (
    "Estimativa para operações comuns (sem day trade), com as regras de 2026. Confira com seu informe da "
    "corretora ou um contador antes de pagar o DARF (código 6015)."
)


def suggest_type(ticker: str) -> str:
    if ticker in KNOWN_ETFS:
        return "etf"
    if ticker.endswith(("32", "33", "34", "35", "39")):
        return "bdr"
    if ticker.endswith("11"):
        return "fii"  # pode ser unit (ex.: TAEE11) — a pessoa corrige
    return "acao"


def _to_trade(t: StockTrade) -> Trade:
    return Trade(t.ticker, t.asset_type, t.side, t.date, t.quantity, t.price, t.fees)


async def _trades(session: AsyncSession, workspace_id: uuid.UUID) -> list[StockTrade]:
    return list(
        await session.scalars(
            select(StockTrade).where(StockTrade.workspace_id == workspace_id).order_by(StockTrade.date, StockTrade.created_at)
        )
    )


def _check_holdings(trades: list[Trade]) -> None:
    """Não deixa vender mais do que se tinha na data."""
    held: dict[str, Decimal] = {}
    for t in sorted(trades, key=lambda t: (t.date, {"split": 0, "buy": 1, "sell": 2}[t.side])):
        qty = held.get(t.ticker, ZERO)
        if t.side == "buy":
            held[t.ticker] = qty + t.quantity
        elif t.side == "split":
            if qty <= 0:
                raise InvalidInput(f"Não há {t.ticker} na carteira em {t.date:%d/%m/%Y} para desdobrar/agrupar.")
            held[t.ticker] = qty * t.quantity
        else:
            if t.quantity > qty + Decimal("0.000001"):
                raise InvalidInput(
                    f"Em {t.date:%d/%m/%Y} você tinha {qty.normalize():f} {t.ticker} — não dá para vender {t.quantity.normalize():f}."
                )
            held[t.ticker] = qty - t.quantity


async def add_trade(session: AsyncSession, ctx: WorkspaceContext, data: TradeIn) -> StockTrade:
    if data.date > dt.date.today():
        raise InvalidInput("A data da operação não pode estar no futuro.")
    if data.side in ("buy", "sell") and data.price <= 0:
        raise InvalidInput("Informe o preço por ação.")
    existing = await _trades(session, ctx.workspace.id)
    new = Trade(data.ticker, data.asset_type, data.side, data.date, data.quantity, data.price, data.fees)
    _check_holdings([*map(_to_trade, existing), new])
    trade = StockTrade(workspace_id=ctx.workspace.id, created_by=ctx.user.id, **data.model_dump())
    if data.side == "split":
        trade.price, trade.fees = ZERO, ZERO
    # Mantém o tipo do ativo consistente em todas as operações do mesmo código.
    for t in existing:
        if t.ticker == data.ticker and t.asset_type != data.asset_type:
            t.asset_type = data.asset_type
    session.add(trade)
    await session.flush()
    return trade


async def delete_trade(session: AsyncSession, workspace_id: uuid.UUID, trade_id: uuid.UUID) -> None:
    trades = await _trades(session, workspace_id)
    target = next((t for t in trades if t.id == trade_id), None)
    if target is None:
        raise NotFound("Operação não encontrada.")
    _check_holdings([_to_trade(t) for t in trades if t.id != trade_id])
    await session.delete(target)
    await session.flush()


async def add_income(session: AsyncSession, ctx: WorkspaceContext, data: IncomeIn) -> StockIncome:
    income = StockIncome(workspace_id=ctx.workspace.id, created_by=ctx.user.id, **data.model_dump())
    session.add(income)
    await session.flush()
    return income


async def delete_income(session: AsyncSession, workspace_id: uuid.UUID, income_id: uuid.UUID) -> None:
    income = await session.scalar(
        select(StockIncome).where(StockIncome.id == income_id, StockIncome.workspace_id == workspace_id)
    )
    if income is None:
        raise NotFound("Provento não encontrado.")
    await session.delete(income)
    await session.flush()


def _due_date(month: str) -> dt.date:
    """Último dia útil (seg–sex) do mês seguinte ao da venda."""
    year, mon = (int(x) for x in month.split("-"))
    year, mon = (year + 1, 1) if mon == 12 else (year, mon + 1)
    day = dt.date(year, mon, calendar.monthrange(year, mon)[1])
    while day.weekday() >= 5:
        day -= dt.timedelta(days=1)
    return day


async def quote(session: AsyncSession, ticker: str) -> QuoteOut:
    quotes = await get_quotes(session, {ticker})
    found = quotes.get(ticker)
    return QuoteOut(
        ticker=ticker, name=found.name if found else None, price=found.price if found else None,
        suggested_type=suggest_type(ticker),
    )


async def overview(
    session: AsyncSession, workspace_id: uuid.UUID, refresh: bool = False, today: dt.date | None = None
) -> StocksOverview:
    today = today or dt.date.today()
    trades = await _trades(session, workspace_id)
    incomes = list(
        await session.scalars(
            select(StockIncome).where(StockIncome.workspace_id == workspace_id).order_by(StockIncome.date.desc())
        )
    )
    book, sales = engine.positions([_to_trade(t) for t in trades])
    open_positions = {k: p for k, p in book.items() if p.quantity > 0}
    quotes = await get_quotes(session, set(open_positions), force=refresh)

    year_ago = today - dt.timedelta(days=365)
    income_12m: dict[str, Decimal] = {}
    for i in incomes:
        if i.date > year_ago:
            income_12m[i.ticker] = income_12m.get(i.ticker, ZERO) + i.amount

    rows: list[PositionOut] = []
    total_value = ZERO
    for ticker, p in open_positions.items():
        qt = quotes.get(ticker)
        value = p.quantity * qt.price if qt else None
        if value is not None:
            total_value += value
        result = value - p.cost if value is not None else None
        rows.append(
            PositionOut(
                ticker=ticker,
                name=qt.name if qt else None,
                asset_type=p.asset_type,
                quantity=clean(p.quantity),
                average_price=p.average.quantize(Decimal("0.0001")),
                cost=q(p.cost),
                price=qt.price.quantize(Decimal("0.01")) if qt else None,
                day_change_pct=(
                    ((qt.price - qt.previous_close) / qt.previous_close).quantize(RATIO)
                    if qt and qt.previous_close
                    else None
                ),
                value=q(value) if value is not None else None,
                result=q(result) if result is not None else None,
                result_pct=(result / p.cost).quantize(RATIO) if result is not None and p.cost > 0 else None,
                weight=None,
                incomes_12m=q(income_12m.get(ticker, ZERO)),
                yield_on_cost_12m=(income_12m.get(ticker, ZERO) / p.cost).quantize(RATIO) if p.cost > 0 else None,
            )
        )
    for r in rows:
        if r.value is not None and total_value > 0:
            r.weight = (r.value / total_value).quantize(RATIO)
    rows.sort(key=lambda r: r.value or r.cost, reverse=True)

    allocation: dict[str, Decimal] = {}
    for r in rows:
        allocation[r.asset_type] = allocation.get(r.asset_type, ZERO) + (r.value if r.value is not None else r.cost)
    alloc_total = sum(allocation.values(), ZERO)

    cost_priced = sum((r.cost for r in rows if r.value is not None), ZERO)
    months = engine.monthly_tax(sales)
    current_key = today.strftime("%Y-%m")
    current = next((m for m in months if m.month == current_key), None)
    sold_now = current.sales_acoes if current else ZERO

    return StocksOverview(
        value=q(total_value),
        cost=q(sum((r.cost for r in rows), ZERO)),
        result=q(total_value - cost_priced),
        result_pct=((total_value - cost_priced) / cost_priced).quantize(RATIO) if cost_priced > 0 else None,
        realized_year=q(sum((s.result for s in sales if s.date.year == today.year), ZERO)),
        incomes_12m=q(sum(income_12m.values(), ZERO)),
        incomes_by_year={y: q(v) for y, v in engine.by_year_incomes([(i.date, i.amount) for i in incomes]).items()},
        month_sales_acoes=q(sold_now),
        exemption_left=q(max(engine.EXEMPTION - sold_now, ZERO)),
        positions=rows,
        allocation=[
            AllocationOut(asset_type=k, value=q(v), weight=(v / alloc_total).quantize(RATIO) if alloc_total else ZERO)
            for k, v in sorted(allocation.items(), key=lambda kv: kv[1], reverse=True)
        ],
        tax_months=[
            TaxMonthOut(
                month=m.month,
                sales_acoes=q(m.sales_acoes),
                sales_total=q(m.sales_total),
                result_acoes=q(m.result["acao"]),
                result_comum=q(m.result["comum"]),
                result_fii=q(m.result["fii"]),
                exempt=m.exempt,
                exempt_profit=q(m.exempt_profit),
                taxable=q(m.taxable["comum"] + m.taxable["fii"]),
                tax=q(m.tax),
                irrf=q(m.irrf),
                darf=q(m.darf),
                carried=q(m.carried),
                due_date=_due_date(m.month) if m.darf > 0 else None,
                losses_comum=m.losses_after["comum"],
                losses_fii=m.losses_after["fii"],
            )
            for m in reversed(months)
        ],
        trades=[
            TradeOut(
                id=t.id, ticker=t.ticker, asset_type=t.asset_type, side=t.side, date=t.date,
                quantity=clean(t.quantity), price=t.price, fees=t.fees,
                total=q(t.quantity * t.price + (t.fees if t.side == "buy" else -t.fees)) if t.side != "split" else ZERO,
                note=t.note,
            )
            for t in reversed(trades)
        ],
        incomes=[
            IncomeOut(id=i.id, ticker=i.ticker, kind=i.kind, date=i.date, amount=i.amount, note=i.note)
            for i in incomes
        ],
        quotes_as_of=max((qt.fetched_at for qt in quotes.values()), default=None),
        quotes_missing=sorted(t for t in open_positions if t not in quotes),
        disclaimer=DISCLAIMER,
    )


# ---------------------------------------------------------------- importação da B3

def _trade_key(ticker: str, side: str, date: dt.date, qty: Decimal, price: Decimal) -> tuple:
    return (ticker, side, date, Decimal(qty).quantize(Decimal("0.000001")), Decimal(price).quantize(Decimal("0.0001")))


def _income_key(ticker: str, kind: str, date: dt.date, amount: Decimal) -> tuple:
    return (ticker, kind, date, Decimal(amount).quantize(Decimal("0.01")))


async def import_b3(session: AsyncSession, ctx: WorkspaceContext, data: bytes, dry_run: bool) -> B3ImportOut:
    try:
        parsed = b3.parse(data)
    except b3.B3FormatError as exc:
        raise InvalidInput(str(exc)) from None
    ws = ctx.workspace.id
    existing = await _trades(session, ws)
    incomes = list(await session.scalars(select(StockIncome).where(StockIncome.workspace_id == ws)))
    types = {t.ticker: t.asset_type for t in existing}

    # Multiconjunto: duas compras iguais no mesmo dia são legítimas; só o excedente é novo.
    seen_trades = Counter(_trade_key(t.ticker, t.side, t.date, t.quantity, t.price) for t in existing if t.side != "split")
    seen_splits = Counter((t.ticker, t.date) for t in existing if t.side == "split")
    seen_incomes = Counter(_income_key(i.ticker, i.kind, i.date, i.amount) for i in incomes)

    rows: list[B3Row] = []
    new_trades: list[Trade] = []
    new_incomes: list[StockIncome] = []
    duplicates = 0

    def take(counter: Counter, key: tuple) -> bool:
        if counter[key] > 0:
            counter[key] -= 1
            return True
        return False

    for t in sorted(parsed.trades, key=lambda t: t.date):
        dup = take(seen_trades, _trade_key(t.ticker, t.side, t.date, t.quantity, t.price))
        duplicates += dup
        rows.append(B3Row(date=t.date, kind=t.side, ticker=t.ticker, quantity=t.quantity, price=t.price,
                          amount=q(t.quantity * t.price), duplicate=dup))
        if not dup:
            types.setdefault(t.ticker, suggest_type(t.ticker))
            new_trades.append(Trade(t.ticker, types[t.ticker], t.side, t.date, t.quantity, t.price, ZERO))

    for e in sorted(parsed.events, key=lambda e: e.date):
        if e.kind == "bonificacao":
            dup = take(seen_trades, _trade_key(e.ticker, "buy", e.date, e.quantity, e.price))
            duplicates += dup
            rows.append(B3Row(date=e.date, kind="bonus", ticker=e.ticker, quantity=e.quantity, price=e.price,
                              amount=q(e.quantity * e.price), duplicate=dup))
            if not dup:
                types.setdefault(e.ticker, suggest_type(e.ticker))
                new_trades.append(Trade(e.ticker, types[e.ticker], "buy", e.date, e.quantity, e.price, ZERO))
            continue
        # Desdobro: a B3 informa as ações recebidas; o fator sai da posição antes da data.
        dup = take(seen_splits, (e.ticker, e.date))
        duplicates += dup
        rows.append(B3Row(date=e.date, kind="split", ticker=e.ticker, quantity=e.quantity, price=None, amount=None,
                          duplicate=dup))
        if dup:
            continue
        held = ZERO
        for t in sorted([*map(_to_trade, existing), *new_trades], key=lambda t: t.date):
            if t.ticker != e.ticker or t.date >= e.date:
                continue
            held = held * t.quantity if t.side == "split" else held + (t.quantity if t.side == "buy" else -t.quantity)
        if held > 0:
            types.setdefault(e.ticker, suggest_type(e.ticker))
            new_trades.append(Trade(e.ticker, types[e.ticker], "split", e.date, (held + e.quantity) / held, ZERO, ZERO))

    for i in sorted(parsed.incomes, key=lambda i: i.date):
        dup = take(seen_incomes, _income_key(i.ticker, i.kind, i.date, i.amount))
        duplicates += dup
        rows.append(B3Row(date=i.date, kind=i.kind, ticker=i.ticker, quantity=None, price=None, amount=i.amount,
                          duplicate=dup))
        if not dup:
            new_incomes.append(StockIncome(workspace_id=ws, created_by=ctx.user.id, ticker=i.ticker, kind=i.kind,
                                           date=i.date, amount=i.amount, note="B3"))

    error = None
    try:
        _check_holdings([*map(_to_trade, existing), *new_trades])
    except InvalidInput as exc:
        error = (f"{exc.message} Importe antes a planilha de negociação do período anterior "
                 "(ou lance a compra à mão) e tente de novo.")

    imported = False
    if not dry_run:
        if error:
            raise InvalidInput(error)
        for t in new_trades:
            session.add(StockTrade(workspace_id=ws, created_by=ctx.user.id, ticker=t.ticker, asset_type=t.asset_type,
                                   side=t.side, date=t.date, quantity=t.quantity.quantize(Decimal("0.000001")),
                                   price=t.price, fees=ZERO, note="B3"))
        session.add_all(new_incomes)
        await session.flush()
        imported = True

    rows.sort(key=lambda r: r.date, reverse=True)
    return B3ImportOut(
        file_kind=parsed.kind, new_trades=len(new_trades), new_incomes=len(new_incomes), duplicates=duplicates,
        ignored=parsed.ignored, rows=rows[:200], error=error, imported=imported,
    )
