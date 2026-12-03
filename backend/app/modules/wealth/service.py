"""Patrimônio total e ajuda para a declaração anual do Imposto de Renda.

Patrimônio = reserva + ações/FIIs (cotação atual; custo quando não há cotação) + cripto
(cotação atual) − saldo devedor dos financiamentos. O saldo das contas correntes não entra:
o Porquinho conhece os lançamentos, mas não o saldo inicial de cada conta.

IR: valores de custo em 31/12 (como o programa pede em "Bens e direitos"), proventos do
ano, saldos devedores e o resumo mensal de renda variável. É um rascunho: confira com os
informes do banco e da corretora.
"""

import datetime as dt
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import WorkspaceContext
from app.modules.accounts import balances as account_balances
from app.modules.crypto import service as crypto
from app.modules.financing import service as financing
from app.modules.investments import service as reserve
from app.modules.stocks import engine as stock_engine
from app.modules.stocks import service as stocks
from app.modules.stocks.models import StockIncome
from app.shared.errors import NotFound
from app.modules.wealth.models import NetWorthSnapshot, WealthAsset
from app.shared.numbers import br
from app.modules.wealth.schemas import (
    CryptoTaxMonthOut,
    TaxAsset,
    TaxDebt,
    TaxIncome,
    TaxMonth,
    TaxReportOut,
    WealthAssetIn,
    WealthAssetOut,
    WealthOut,
    WealthPart,
    WealthPoint,
)

ZERO = Decimal("0")
CENT = Decimal("0.01")


def q(v: Decimal) -> Decimal:
    return v.quantize(CENT)


def _brl(v: Decimal) -> str:
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def paid_equity(f, balance: Decimal) -> Decimal:
    """O que já é seu num financiamento: entrada + valor financiado já amortizado."""
    return (f.down_payment or ZERO) + max(ZERO, f.principal - balance)


def _debt_at(f, day: dt.date) -> Decimal:
    """Saldo devedor no fim do dia: último saldo de parcela/amortização até a data."""
    evo = financing.evolve(f)
    rows = [r for r in [*evo.history, *evo.projection] if r.balance_after is not None and r.due_date <= day]
    if rows:
        return max(rows, key=lambda r: r.due_date).balance_after
    return f.principal if (f.signed_on or f.first_due) <= day else ZERO


async def overview(session: AsyncSession, ctx: WorkspaceContext, today: dt.date | None = None) -> WealthOut:
    today = today or dt.date.today()
    ws = ctx.workspace.id
    notes = []
    moves = await reserve._moves(session, ws)
    reserve_value = q(reserve.balance_at(moves))

    st = await stocks.overview(session, ws, today=today)
    stocks_value = q(sum((p.value if p.value is not None else p.cost for p in st.positions), ZERO))
    if st.quotes_missing:
        notes.append(f"Sem cotação agora para {', '.join(st.quotes_missing)}: entrou o valor de custo.")

    pf = await crypto.portfolio(session, ws)
    crypto_value = q(pf.value_brl)
    if pf.assets and not pf.prices_available:
        notes.append("Cotação de cripto indisponível no momento: o valor pode estar zerado.")

    all_fins = await financing._load_all(session, ws)
    fins = [f for f in all_fins if f.is_active]
    balances = {f.id: financing.evolve(f, today).today_state.balance for f in all_fins}

    goods = await list_goods(session, ws, all_fins, balances)
    goods_value = q(sum((g.value for g in goods), ZERO))
    linked = {g.financing_id for g in goods if g.financing_id}

    # Financiamento ligado a um bem: o bem entra pelo valor e a dívida pode ser descontada.
    # Sem bem cadastrado: entra o que já é seu — a entrada mais o que já foi amortizado.
    debts = q(sum((balances[f.id] for f in fins if f.id in linked), ZERO))
    unlinked = [f for f in fins if f.id not in linked]
    paid_value = q(sum((paid_equity(f, balances[f.id]) for f in unlinked), ZERO))

    views = [v for v in await account_balances.workspace_views(session, ws) if v.estimate is not None]
    cash_value = q(sum((v.estimate for v in views), ZERO))

    assets = goods_value + paid_value + cash_value + reserve_value + stocks_value + crypto_value
    total = q(assets - debts)
    parts = [
        WealthPart(key="goods", label="Bens (imóveis, veículos…)", value=goods_value,
                   detail=", ".join(g.name for g in goods) or None),
        WealthPart(key="paid", label="Já pago dos financiamentos", value=paid_value,
                   detail=" · ".join(f"{f.name}: entrada {_brl(f.down_payment or ZERO)} + amortizado "
                                     f"{_brl(q(f.principal - balances[f.id]))}" for f in unlinked) or None),
        WealthPart(key="cash", label="Dinheiro em conta", value=cash_value,
                   detail=" · ".join(f"{v.account.name}: {_brl(v.estimate)} em {v.as_of:%d/%m}" for v in views) or None),
        WealthPart(key="reserve", label="Reserva de emergência", value=reserve_value),
        WealthPart(key="stocks", label="Ações e FIIs", value=stocks_value,
                   detail=f"{len(st.positions)} ativo(s)" if st.positions else None),
        WealthPart(key="crypto", label="Criptomoedas", value=crypto_value,
                   detail=f"{len(pf.assets)} ativo(s)" if pf.assets else None),
        WealthPart(key="debts", label="Financiamentos (saldo devedor)", value=debts,
                   detail=", ".join(f.name for f in fins if f.id in linked) or None),
    ]

    month = today.replace(day=1)
    snap = await session.scalar(
        select(NetWorthSnapshot).where(NetWorthSnapshot.workspace_id == ws, NetWorthSnapshot.month == month)
    )
    if snap is None:
        snap = NetWorthSnapshot(workspace_id=ws, month=month)
        session.add(snap)
    snap.reserve, snap.stocks, snap.crypto, snap.goods, snap.cash, snap.debts, snap.total = (
        reserve_value, stocks_value, crypto_value, goods_value + paid_value, cash_value, debts, total)
    snap.updated_at = dt.datetime.now(dt.UTC)
    await session.commit()

    history = list(await session.scalars(
        select(NetWorthSnapshot).where(NetWorthSnapshot.workspace_id == ws).order_by(NetWorthSnapshot.month)
    ))
    points = [
        WealthPoint(month=h.month.strftime("%Y-%m"), assets=q(h.goods + h.cash + h.reserve + h.stocks + h.crypto), debts=h.debts,
                    total=h.total)
        for h in history[-24:]
    ]
    change = q(points[-1].total - points[-2].total) if len(points) >= 2 else None
    if not views:
        notes.append("Saldo das contas correntes: informe em Configurações → Contas (opcional).")
    if goods:
        notes.append("Bens entram pelo valor que você informou como \"vale hoje\"; atualize de vez em quando.")
    if unlinked:
        notes.append("Financiamento sem bem cadastrado entra pelo que já foi pago (entrada + amortizado). "
                     "Cadastre o bem e ligue ao financiamento para usar o valor de mercado.")
    from app.modules.envelopes import service as envelopes

    return WealthOut(parts=parts, assets=q(assets), debts=debts, total=total, total_without_debts=q(assets),
                     change=change, history=points, goods=goods, notes=notes,
                     envelopes=await envelopes.total_balance(session, ws))


async def list_goods(session: AsyncSession, ws, fins=None, balances=None) -> list[WealthAssetOut]:
    rows = list(await session.scalars(select(WealthAsset).where(WealthAsset.workspace_id == ws)
                                      .order_by(WealthAsset.value.desc())))
    if fins is None:
        fins = await financing._load_all(session, ws)
        balances = {f.id: financing.evolve(f).today_state.balance for f in fins}
    names = {f.id: f.name for f in fins}
    by_id = {f.id: f for f in fins}
    return [
        WealthAssetOut(id=g.id, kind=g.kind, name=g.name, value=g.value, purchase_value=g.purchase_value,
                       purchase_date=g.purchase_date, financing_id=g.financing_id,
                       financing_name=names.get(g.financing_id), financing_balance=balances.get(g.financing_id),
                       financing_paid=(q(paid_equity(by_id[g.financing_id], balances[g.financing_id]))
                                       if g.financing_id in by_id else None))
        for g in rows
    ]


async def save_good(session: AsyncSession, ws, data: WealthAssetIn, asset_id=None) -> None:
    if data.financing_id:
        f = await financing.get(session, ws, data.financing_id)  # garante que é do mesmo espaço
        data = data.model_copy(update={"financing_id": f.id})
    if asset_id:
        g = await session.get(WealthAsset, asset_id)
        if g is None or g.workspace_id != ws:
            raise NotFound("Bem não encontrado.")
        for k, v in data.model_dump().items():
            setattr(g, k, v)
    else:
        session.add(WealthAsset(workspace_id=ws, **data.model_dump()))
    await session.flush()


async def delete_good(session: AsyncSession, ws, asset_id) -> None:
    g = await session.get(WealthAsset, asset_id)
    if g is None or g.workspace_id != ws:
        raise NotFound("Bem não encontrado.")
    await session.delete(g)
    await session.flush()


# ------------------------------------------------------------------ IR


STOCK_GROUPS = {
    "acao": ("03 – Participações societárias", "01", "Ações"),
    "fii": ("07 – Fundos", "03", "Cotas de fundo imobiliário"),
    "etf": ("07 – Fundos", None, "Cotas de ETF (confira o código no programa)"),
    "bdr": ("04 – Aplicações e investimentos", None, "BDR (confira o código no programa)"),
}
GOODS_CODES = {
    "apartamento": ("01 – Bens imóveis", "11"),
    "casa": ("01 – Bens imóveis", "12"),
    "terreno": ("01 – Bens imóveis", "13"),
    "carro": ("02 – Bens móveis", "01"),
    "moto": ("02 – Bens móveis", "01"),
}
STABLES = {"USDT", "USDC", "DAI", "USDC.e", "BUSD", "TUSD", "FDUSD", "PYUSD"}


async def tax_report(session: AsyncSession, ctx: WorkspaceContext, year: int) -> TaxReportOut:
    ws = ctx.workspace.id
    end, prev_end = dt.date(year, 12, 31), dt.date(year - 1, 12, 31)
    notes = [
        "Rascunho para conferência: use sempre os informes de rendimentos do banco e da corretora.",
        "Em \"Bens e direitos\" vale o custo de aquisição (não o valor de mercado).",
    ]

    # ---- ações e FIIs: custo em 31/12
    trades = [stocks._to_trade(t) for t in await stocks._trades(session, ws)]
    book_now, sales = stock_engine.positions([t for t in trades if t.date <= end])
    book_prev, _ = stock_engine.positions([t for t in trades if t.date <= prev_end])
    assets: list[TaxAsset] = []
    for ticker in sorted(set(book_now) | set(book_prev)):
        now, prev = book_now.get(ticker), book_prev.get(ticker)
        if not ((now and now.quantity > 0) or (prev and prev.quantity > 0)):
            continue
        kind = (now or prev).asset_type
        group, code, label = STOCK_GROUPS.get(kind, STOCK_GROUPS["acao"])
        qty = now.quantity if now else ZERO
        assets.append(TaxAsset(
            group=group, code=code, name=ticker,
            discrimination=(f"{br(qty)} {label.split(' (')[0].lower()} {ticker}, preço médio "
                            f"{_brl(now.average if now else ZERO)}, custódia na corretora."),
            previous=q(prev.cost if prev and prev.quantity > 0 else ZERO),
            current=q(now.cost if now and now.quantity > 0 else ZERO),
        ))

    # ---- cripto: custo em 31/12
    pf_now = await crypto.portfolio(session, ws, until=end)
    pf_prev = await crypto.portfolio(session, ws, until=prev_end)
    prev_by = {a.asset: a for a in pf_prev.assets}
    for a in pf_now.assets:
        p = prev_by.pop(a.asset, None)
        code = "01" if a.asset == "BTC" else "03" if a.asset in STABLES else "02"
        assets.append(TaxAsset(
            group="08 – Criptoativos", code=code, name=a.asset,
            discrimination=f"{br(a.quantity)} {a.asset} em carteira própria (autocustódia).",
            previous=q(p.cost_basis_brl or ZERO) if p else ZERO, current=q(a.cost_basis_brl or ZERO),
        ))
        if not a.cost_complete:
            notes.append(f"{a.asset}: falta cotação de alguma entrada; informe o custo real na aba de cripto.")
    for a in prev_by.values():
        assets.append(TaxAsset(group="08 – Criptoativos", code=None, name=a.asset,
                               discrimination=f"{a.asset} vendido/transferido em {year}.",
                               previous=q(a.cost_basis_brl or ZERO), current=ZERO))

    # ---- bens: custo de aquisição
    for g in await session.scalars(select(WealthAsset).where(WealthAsset.workspace_id == ws)):
        group, code = GOODS_CODES.get(g.kind, (None, None))
        cost = g.purchase_value if g.purchase_value is not None else None
        bought = g.purchase_date
        prev_v = cost if cost is not None and bought and bought <= prev_end else ZERO
        now_v = cost if cost is not None and (bought is None or bought <= end) else ZERO
        if cost is None:
            notes.append(f"{g.name}: informe o valor e a data de compra para aparecer em Bens e direitos.")
            continue
        assets.append(TaxAsset(
            group=group or "Outros bens", code=code, name=g.name,
            discrimination=(f"{g.name}, adquirido em {bought:%d/%m/%Y}" if bought else g.name)
            + (" (financiado: informe também em Dívidas e ônus)." if g.financing_id else "."),
            previous=q(prev_v), current=q(now_v),
        ))

    # ---- reserva
    moves = await reserve._moves(session, ws)
    r_now, r_prev = reserve.balance_at(moves, end), reserve.balance_at(moves, prev_end)
    if r_now or r_prev:
        assets.append(TaxAsset(
            group="04 – Aplicações e investimentos", code=None, name="Reserva de emergência",
            discrimination="Saldo da aplicação da reserva. Use o valor do informe do banco (pode incluir rendimentos).",
            previous=q(r_prev), current=q(r_now),
        ))

    # ---- proventos do ano
    incomes_rows = await session.scalars(
        select(StockIncome).where(StockIncome.workspace_id == ws, StockIncome.date >= dt.date(year, 1, 1),
                                  StockIncome.date <= end)
    )
    by: dict[tuple[str, str], Decimal] = defaultdict(lambda: ZERO)
    for i in incomes_rows:
        by[(i.kind, i.ticker)] += i.amount
    incomes = [TaxIncome(kind=k, ticker=t, amount=q(v)) for (k, t), v in sorted(by.items())]
    totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for i in incomes:
        totals[i.kind] += i.amount

    # ---- dívidas
    debts = []
    for f in await financing._load_all(session, ws):
        evo = financing.evolve(f)
        paid = sum((r.paid_amount or r.total for r in [*evo.history, *evo.projection]
                    if r.kind == "installment" and r.due_date.year == year and r.due_date <= dt.date.today()), ZERO)
        prev, now = _debt_at(f, prev_end), _debt_at(f, end)
        if prev or now:
            debts.append(TaxDebt(name=f.name, lender=f.lender, previous=q(prev), current=q(now), paid_in_year=q(paid)))

    # ---- renda variável mês a mês
    months = [m for m in stock_engine.monthly_tax(sales) if m.month.startswith(str(year))]
    stock_months = [
        TaxMonth(month=m.month, sales_acoes=q(m.sales_acoes),
                 result=q(m.result["acao"] + m.result["comum"] + m.result["fii"]), exempt=m.exempt,
                 darf=q(m.darf), due_date=stocks._due_date(m.month) if m.darf > 0 else None)
        for m in months
    ]
    if any(m.darf > 0 for m in months):
        notes.append("Meses com DARF: confira se foram pagos; o programa pede o imposto pago em Renda Variável.")

    # ---- cripto: ganho de capital mês a mês
    pf_all = await crypto.portfolio(session, ws)
    crypto_months = [m for m in pf_all.tax_months if m.month.startswith(str(year))]
    if any(not m.exempt for m in crypto_months):
        notes.append("Cripto: meses com vendas acima de R$ 35 mil têm ganho tributável (DARF 4600); o ganho de "
                      "capital vai no programa GCAP. Saídas que não foram venda podem ser marcadas na aba Cripto.")

    return TaxReportOut(
        crypto_months=[CryptoTaxMonthOut(month=m.month, operations=m.operations, sales=m.sales, gain=m.gain,
                                         exempt=m.exempt, tax=m.tax, due_date=m.due_date, incomplete=m.incomplete)
                       for m in crypto_months],
        crypto_tax_total=q(sum((m.tax for m in crypto_months), ZERO)),
        year=year, assets=assets, incomes=incomes, incomes_total={k: q(v) for k, v in totals.items()},
        debts=debts, stock_months=stock_months, darf_total=q(sum((m.darf for m in months), ZERO)),
        exempt_profit_total=q(sum((m.exempt_profit for m in months), ZERO)), notes=notes,
    )
