import datetime as dt
import uuid
from decimal import Decimal
from typing import Literal

from sqlalchemy import select
from fastapi import APIRouter, Response, status

from app.core.deps import CurrentUser, CurrentWorkspace, DbSession
from app.modules.crypto.models import CryptoWallet
from app.modules.crypto import analysis, service
from app.modules.viewcache import service as viewcache
from app.modules.crypto.schemas import (
    AddressIn,
    AddressOut,
    BtcAnalysisOut,
    ChainOut,
    PortfolioOut,
    CryptoSaleOut,
    EntryCostIn,
    NotSaleIn,
    ProceedsIn,
    EntryOut,
    SavedPeriodIn,
    SyncOut,
    WalletIn,
    WalletUpdate,
)
from app.shared.errors import AppError, InvalidInput

router = APIRouter(prefix="/crypto", tags=["crypto"])


@router.get("/chains", response_model=list[ChainOut])
async def chains(ctx: CurrentWorkspace) -> list[ChainOut]:
    return service.list_chains()


@router.get("/portfolio", response_model=PortfolioOut, summary="Posições, preço médio e carteiras")
async def portfolio(
    ctx: CurrentWorkspace,
    session: DbSession,
    date_from: dt.date | None = None,
    date_to: dt.date | None = None,
    refresh: bool = False,
) -> PortfolioOut:
    if date_from and date_to and date_from > date_to:
        raise InvalidInput("A data inicial é posterior à final.")
    if date_from or date_to:
        return await service.portfolio(session, ctx.workspace.id, date_from, date_to)

    async def compute(s, ws_id):
        result = await service.portfolio(s, ws_id)
        await s.flush()
        return result

    return await viewcache.get(session, ctx.workspace.id, "crypto", PortfolioOut, compute,
                               dt.timedelta(minutes=2), refresh)


@router.post("/addresses", response_model=AddressOut, status_code=status.HTTP_201_CREATED,
             summary="Cadastra um endereço procurando em todas as redes (como carteiras multichain)")
async def add_address(payload: AddressIn, ctx: CurrentWorkspace, session: DbSession) -> AddressOut:
    result, wallets = await service.add_address(session, ctx.workspace.id, ctx.user.id, payload)
    await session.commit()
    for wallet in wallets:
        sync = await service.sync_wallet(session, wallet)
        await session.commit()
        result.new_movements += sync.new_movements
        if not sync.ok and sync.error:
            result.sync_errors[wallet.chain] = sync.error
    return result


@router.post("/wallets", response_model=SyncOut, status_code=status.HTTP_201_CREATED,
             summary="Cadastra um endereço público e já sincroniza")
async def add_wallet(payload: WalletIn, ctx: CurrentWorkspace, session: DbSession) -> SyncOut:
    wallet = await service.create_wallet(session, ctx.workspace.id, ctx.user.id, payload)
    await session.commit()
    result = await service.sync_wallet(session, wallet)
    await session.commit()
    return result


@router.post(
    "/sync-stale",
    summary="Atualiza as carteiras do espaço lidas há mais de 1 hora (chamado ao abrir a aba Cripto)",
)
async def sync_stale(ctx: CurrentWorkspace, session: DbSession) -> dict[str, int]:
    return {"synced": await service.sync_stale(session, ctx.workspace.id)}


@router.post("/wallets/{wallet_id}/sync", response_model=SyncOut)
async def sync(wallet_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession, full: bool = False) -> SyncOut:
    wallet = await service.get_wallet(session, ctx.workspace.id, wallet_id)
    if full:
        wallet.sync_cursor = None
    result = await service.sync_wallet(session, wallet)
    await session.commit()
    return result


@router.patch("/wallets/{wallet_id}", status_code=status.HTTP_204_NO_CONTENT)
async def rename(wallet_id: uuid.UUID, payload: WalletUpdate, ctx: CurrentWorkspace, session: DbSession) -> Response:
    wallet = await service.get_wallet(session, ctx.workspace.id, wallet_id)
    wallet.label = payload.label or None
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/wallets/{wallet_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete(wallet_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession) -> Response:
    wallet = await service.get_wallet(session, ctx.workspace.id, wallet_id)
    await service.delete_wallet(session, wallet)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/entries", response_model=list[EntryOut], summary="Entradas de um ativo, para informar o custo real")
async def entries(asset: str, ctx: CurrentWorkspace, session: DbSession) -> list[EntryOut]:
    rows = await service.list_entries(session, ctx.workspace.id, asset)
    wallets = await session.scalars(select(CryptoWallet).where(CryptoWallet.workspace_id == ctx.workspace.id))
    chains = {w.id: w.chain for w in wallets}
    return [
        EntryOut(
            id=m.id, occurred_at=m.occurred_at, chain=chains.get(m.wallet_id, ""), quantity=m.quantity,
            day_cost_brl=(m.quantity * m.price_brl).quantize(Decimal("0.01")) if m.price_brl is not None else None,
            day_cost_usd=(m.quantity * m.price_usd).quantize(Decimal("0.01")) if m.price_usd is not None else None,
            cost_brl=m.cost_brl, cost_usd=m.cost_usd, manual=m.cost_brl is not None,
        )
        for m in rows
    ]


@router.put("/entries/{movement_id}/cost", status_code=status.HTTP_204_NO_CONTENT, summary="Informar quanto pagou")
async def set_cost(movement_id: uuid.UUID, payload: EntryCostIn, ctx: CurrentWorkspace, session: DbSession) -> Response:
    await service.set_entry_cost(session, ctx.workspace.id, movement_id, payload.cost_brl, payload.cost_usd)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/sales", response_model=list[CryptoSaleOut],
            summary="Saídas tratadas como venda (IR): de um mês e/ou de um ativo")
async def sales(ctx: CurrentWorkspace, session: DbSession, month: str | None = None,
                asset: str | None = None) -> list[CryptoSaleOut]:
    pf = await service.portfolio(session, ctx.workspace.id)
    out = [x for x in pf.sales
           if (month is None or x.date.astimezone(dt.UTC).strftime("%Y-%m") == month)
           and (asset is None or x.asset == asset)]
    return sorted(out, key=lambda x: x.date, reverse=True)


@router.put("/sales/{movement_id}/proceeds", status_code=status.HTTP_204_NO_CONTENT,
            summary="Informar quanto recebeu numa venda (vazio = valor de mercado do dia)")
async def proceeds(movement_id: uuid.UUID, payload: ProceedsIn, ctx: CurrentWorkspace, session: DbSession) -> Response:
    await service.set_proceeds(session, ctx.workspace.id, movement_id, payload.proceeds_brl)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/movements/{movement_id}/not-sale", status_code=status.HTTP_204_NO_CONTENT,
            summary="Marcar uma saída como \"não foi venda\" (fica fora do ganho de capital)")
async def not_sale(movement_id: uuid.UUID, payload: NotSaleIn, ctx: CurrentWorkspace, session: DbSession) -> Response:
    await service.set_not_sale(session, ctx.workspace.id, movement_id, payload.not_sale)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/periods", status_code=status.HTTP_201_CREATED, summary="Salvar período de preço médio")
async def save_period(payload: SavedPeriodIn, ctx: CurrentWorkspace, session: DbSession) -> dict:
    period = await service.save_period(session, ctx.workspace.id, ctx.user.id, payload)
    await session.commit()
    return {"id": str(period.id)}


@router.put("/periods/{period_id}", status_code=status.HTTP_204_NO_CONTENT)
async def update_period(period_id: uuid.UUID, payload: SavedPeriodIn, ctx: CurrentWorkspace, session: DbSession) -> Response:
    await service.update_period(session, ctx.workspace.id, period_id, payload)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/periods/{period_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_period(period_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession) -> Response:
    await service.delete_period(session, ctx.workspace.id, period_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _r(value: float | None) -> float | None:
    return round(value, 2) if value is not None else None


@router.get("/analysis/btc", response_model=BtcAnalysisOut, summary="Análise gráfica automatizada do Bitcoin")
async def btc_analysis(
    user: CurrentUser,
    session: DbSession,
    range: Literal["1y", "2y", "4y", "all"] = "4y",  # noqa: A002
    currency: Literal["usd", "brl"] = "usd",
) -> BtcAnalysisOut:
    series = await analysis.ensure_history(session)
    if currency == "brl":
        series = await analysis.to_brl(session, series)
    # O histórico vai até ontem (fechamento diário); hoje entra com a cotação de agora.
    live = await analysis.live_price(session, currency)
    today = analysis.dt.date.today()
    if live is not None and series.days and series.days[-1] < today:
        series.days.append(today)
        series.closes.append(live)
    if len(series.days) < 400:
        raise AppError("Ainda não há histórico suficiente do Bitcoin. Tente de novo em instantes.")
    result = analysis.trim(analysis.compute(series, analysis.dt.date.today()), range)
    result["points"] = [
        {k: (_r(v) if isinstance(v, float) else v) for k, v in p.items()} for p in result["points"]
    ]
    for key in ("price", "ath", "sma50", "sma200", "wma200"):
        result[key] = _r(result[key])
    result["levels"] = {k: _r(v) for k, v in result["levels"].items()}
    return BtcAnalysisOut(
        **result,
        currency=currency.upper(),
        range=range,
        disclaimer=analysis.DISCLAIMER,
        live=live is not None,
        updated_at=dt.datetime.now(dt.UTC),
        source="Coinbase (BTC-USD, diário)" + (" × PTAX/BCB" if currency == "brl" else ""),
    )
