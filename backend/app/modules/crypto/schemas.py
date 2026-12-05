import datetime as dt
import uuid
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, model_validator


class ChainOut(BaseModel):
    key: str
    name: str
    native_symbol: str
    available: bool
    note: str | None


class WalletIn(BaseModel):
    chain: Annotated[str, StringConstraints(max_length=20)]
    address: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=100)]
    label: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None


class WalletUpdate(BaseModel):
    label: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None


class WalletBalance(BaseModel):
    asset: str
    quantity: Decimal
    value_brl: Decimal | None
    value_usd: Decimal | None = None
    priced: bool


class WalletOut(BaseModel):
    value_usd: Decimal | None = None
    id: uuid.UUID
    chain: str
    chain_name: str
    address: str
    label: str | None
    explorer_url: str
    last_synced_at: dt.datetime | None
    last_sync_error: str | None
    balances: list[WalletBalance]
    value_brl: Decimal | None
    reported_native_balance: Decimal | None
    native_mismatch: bool  # saldo calculado ≠ saldo na rede (histórico incompleto)


class AssetPosition(BaseModel):
    asset: str
    price_symbol: str | None
    quantity: Decimal
    average_cost_usd: Decimal | None
    average_cost_brl: Decimal | None
    cost_basis_brl: Decimal | None
    price_usd: Decimal | None
    price_brl: Decimal | None
    value_brl: Decimal | None
    pnl_brl: Decimal | None
    pnl_pct: Decimal | None
    cost_complete: bool
    cost_basis_usd: Decimal | None = None
    value_usd: Decimal | None = None
    pnl_usd: Decimal | None = None
    pnl_pct_usd: Decimal | None = None  # todas as entradas tinham cotação histórica


class PeriodAsset(BaseModel):
    asset: str
    buys: int
    bought_quantity: Decimal
    bought_brl: Decimal | None
    bought_usd: Decimal | None
    average_brl: Decimal | None  # preço médio das compras do período
    average_usd: Decimal | None
    sold_quantity: Decimal
    sold_brl: Decimal | None
    sold_usd: Decimal | None = None
    complete: bool
    # Preço médio do que saiu (vendido/enviado) e a diferença para o preço médio de compra.
    sold_average_brl: Decimal | None = None
    sold_average_usd: Decimal | None = None
    difference_brl: Decimal | None = None  # por unidade: venda − compra
    difference_usd: Decimal | None = None
    difference_pct: Decimal | None = None  # (venda − compra) / compra
    # Total: quanto o que saiu tinha custado (preço médio de compra × quantidade) e o lucro.
    sold_cost_brl: Decimal | None = None
    sold_cost_usd: Decimal | None = None
    profit_brl: Decimal | None = None  # valor vendido − custo do que saiu
    profit_usd: Decimal | None = None


class PeriodOut(BaseModel):
    date_from: dt.date
    date_to: dt.date
    assets: list[PeriodAsset]


class SavedPeriodIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    date_from: dt.date
    date_to: dt.date | None = None  # vazio = até hoje

    @model_validator(mode="after")
    def _order(self) -> "SavedPeriodIn":
        if self.date_to is not None and self.date_to < self.date_from:
            raise ValueError("A data final precisa ser depois da inicial.")
        return self


class SavedPeriodOut(PeriodOut):
    id: uuid.UUID
    name: str
    ongoing: bool  # sem data final: vai até hoje


class CryptoWarning(BaseModel):
    kind: str  # lookalike_address | fake_token
    chain: str
    tx_hash: str
    date: dt.date
    asset: str
    counterparty: str | None
    resembles: str | None
    message: str


class CryptoTaxMonth(BaseModel):
    month: str
    operations: int
    sales: Decimal  # total alienado no mês (R$)
    gain: Decimal
    loss: Decimal
    exempt: bool  # vendas do mês até R$ 35 mil
    tax: Decimal
    due_date: dt.date | None
    incomplete: bool


class CryptoSaleOut(BaseModel):
    movement_id: uuid.UUID
    date: dt.datetime
    asset: str
    quantity: Decimal
    proceeds: Decimal | None  # recebido (informado) ou valor de mercado do dia
    cost: Decimal | None
    gain: Decimal | None
    counterparty: str | None
    informed: bool = False
    sale_price_brl: Decimal | None = None  # preço de venda por unidade
    cost_price_brl: Decimal | None = None  # custo médio por unidade da parte vendida


class RealizedAsset(BaseModel):
    """Vendas de um ativo: preço médio de venda, custo médio e lucro realizado."""

    asset: str
    sales: int
    quantity: Decimal
    average_sale_brl: Decimal | None
    average_cost_brl: Decimal | None
    proceeds_brl: Decimal | None
    cost_brl: Decimal | None
    gain_brl: Decimal | None
    gain_pct: Decimal | None
    complete: bool  # todas as vendas têm valor e custo
    last_sale: dt.date


class ProceedsIn(BaseModel):
    proceeds_brl: Decimal | None = Field(default=None, gt=0, max_digits=16, decimal_places=2)


class NotSaleIn(BaseModel):
    not_sale: bool


class PortfolioOut(BaseModel):
    cached_at: dt.datetime | None = None  # último cálculo guardado (None = calculado agora)
    assets: list[AssetPosition]
    other_tokens: int  # tokens sem cotação (ex.: airdrops), escondidos dos totais
    wallets: list[WalletOut]
    value_brl: Decimal
    cost_brl: Decimal
    pnl_brl: Decimal
    value_usd: Decimal = Decimal("0")
    cost_usd: Decimal = Decimal("0")
    pnl_usd: Decimal = Decimal("0")
    prices_available: bool
    period: PeriodOut | None = None
    saved_periods: list[SavedPeriodOut] = []
    warnings: list[CryptoWarning] = []
    tax_months: list[CryptoTaxMonth] = []
    sales: list[CryptoSaleOut] = Field(default_factory=list, exclude=True)  # para /crypto/sales
    realized: list[RealizedAsset] = []  # lucro realizado por ativo (vendas)


class AddressIn(BaseModel):
    address: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=100)]
    label: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None


class ChainCheck(BaseModel):
    chain: str
    name: str
    status: str  # found | empty | already | unavailable | error
    error: str | None = None


class AddressOut(BaseModel):
    address: str
    checks: list[ChainCheck]
    added: list[str]  # redes cadastradas agora
    sync_errors: dict[str, str]
    new_movements: int


class SyncOut(BaseModel):
    ok: bool
    new_movements: int
    error: str | None


class ChartPoint(BaseModel):
    date: dt.date
    close: float
    sma50: float | None
    sma200: float | None
    wma200: float | None


class ChartMarker(BaseModel):
    date: dt.date
    kind: str  # buy | sell | high | low | halving | pi_top
    label: str


class CyclePhase(BaseModel):
    key: str
    label: str
    description: str
    months_since_halving: float
    last_halving: dt.date
    next_halving_estimate: dt.date
    days_to_next_halving: int


class Zone(BaseModel):
    key: str  # compra_forte | compra | neutra | atencao | venda
    label: str
    reasons: list[str]


class Levels(BaseModel):
    buy_mayer: float | None
    sell_mayer: float | None
    wma200: float | None


class BtcAnalysisOut(BaseModel):
    currency: str
    range: str
    as_of: dt.date
    price: float
    change_1d: float | None
    ath: float
    ath_date: dt.date
    drawdown: float | None
    sma50: float | None
    sma200: float | None
    wma200: float | None
    mayer: float | None
    pi_ratio: float | None
    phase: CyclePhase
    zone: Zone
    levels: Levels
    points: list[ChartPoint]
    markers: list[ChartMarker]
    disclaimer: str
    source: str
    live: bool = False  # o último ponto é a cotação de agora (não o fechamento)
    updated_at: dt.datetime | None = None


class EntryOut(BaseModel):
    id: uuid.UUID
    occurred_at: dt.datetime
    chain: str
    quantity: Decimal
    day_cost_brl: Decimal | None  # quantidade × cotação do dia
    day_cost_usd: Decimal | None
    cost_brl: Decimal | None  # custo informado
    cost_usd: Decimal | None
    manual: bool


class EntryCostIn(BaseModel):
    cost_brl: Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=2)] | None = None  # vazio = volta ao do dia
    cost_usd: Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=2)] | None = None
