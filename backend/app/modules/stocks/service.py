"""Carteira de ações, FIIs, ETFs e BDRs: posições, proventos e apuração mensal de IR."""

import calendar
import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import WorkspaceContext
from app.modules.stocks import engine
from app.modules.stocks.engine import Trade, q
from app.modules.stocks.models import StockIncome, StockTrade
from app.modules.stocks.quotes import get_quotes
from app.modules.stocks.schemas import (
    AllocationOut,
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
                quantity=p.quantity.normalize(),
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
                quantity=t.quantity.normalize(), price=t.price, fees=t.fees,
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
