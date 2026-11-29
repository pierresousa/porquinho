import datetime as dt
import uuid
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Money = Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)]
PositiveMoney = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)]
Rate = Annotated[Decimal, Field(ge=0, le=100, max_digits=12, decimal_places=6)]
IndexPct = Annotated[Decimal, Field(ge=-5, le=10, max_digits=12, decimal_places=6)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
System = Literal["price", "sac"]
ExtraMode = Literal["term", "payment"]


class FinancingIn(BaseModel):
    name: Name
    lender: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None
    system: System = "price"
    principal: PositiveMoney
    annual_rate: Rate
    term_months: Annotated[int, Field(ge=1, le=600)]
    first_due: dt.date
    signed_on: dt.date | None = None
    index_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=10)] | None = None
    index_monthly_pct: IndexPct = Decimal("0")
    monthly_fees: Money = Decimal("0")
    property_value: Money | None = None
    down_payment: Money | None = None  # entrada paga na compra
    notes: Annotated[str, StringConstraints(max_length=2000)] | None = None


class FinancingUpdate(BaseModel):
    name: Name | None = None
    lender: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None
    system: System | None = None
    principal: PositiveMoney | None = None
    annual_rate: Rate | None = None
    term_months: Annotated[int, Field(ge=1, le=600)] | None = None
    first_due: dt.date | None = None
    index_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=10)] | None = None
    index_monthly_pct: IndexPct | None = None
    monthly_fees: Money | None = None
    property_value: Money | None = None
    down_payment: Money | None = None
    notes: Annotated[str, StringConstraints(max_length=2000)] | None = None
    is_active: bool | None = None


class ExtraIn(BaseModel):
    date: dt.date
    amount: PositiveMoney
    mode: ExtraMode = "term"


class ScheduleRow(BaseModel):
    kind: Literal["installment", "grace", "extra"]
    status: Literal["paid", "estimated", "projected"]  # pago (extrato) · estimado até hoje · futuro
    number: int | None
    due_date: dt.date
    amortization: Decimal
    interest: Decimal
    correction: Decimal
    fees: Decimal  # seguros + taxas
    total: Decimal
    balance_after: Decimal | None
    paid_on: dt.date | None = None
    paid_amount: Decimal | None = None
    entry_id: uuid.UUID | None = None  # amortizações lançadas à mão podem ser removidas
    removable: bool = False


class FinancingSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    lender: str | None
    system: System
    principal: Decimal
    annual_rate: Decimal
    term_months: int
    first_due: dt.date
    signed_on: dt.date | None
    index_name: str | None
    index_monthly_pct: Decimal
    monthly_fees: Decimal
    property_value: Decimal | None
    down_payment: Decimal | None = None
    asset_value: Decimal | None = None  # valor do bem: informado ou entrada + valor financiado
    total_cost: Decimal | None = None  # entrada + tudo pago + tudo que falta pagar
    cet_pct: Decimal | None
    source: Literal["manual", "import"]
    notes: str | None
    is_active: bool

    current_balance: Decimal
    balance_estimated: bool  # saldo calculado (sem extrato recente)
    last_statement_date: dt.date | None
    paid_installments: int
    remaining_installments: int
    next_due: dt.date | None
    next_payment: Decimal | None
    end_date: dt.date | None
    amortized_pct: Decimal  # quanto do valor financiado já foi amortizado (0..1)
    paid_so_far: Decimal  # prestações + amortizações extras já pagas
    paid_installments_total: Decimal = Decimal("0")  # prestações já pagas (valor pago)
    paid_extras_total: Decimal = Decimal("0")  # amortizações extras já feitas
    paid_principal: Decimal = Decimal("0")  # do que foi pago, quanto abateu o saldo
    paid_charges: Decimal = Decimal("0")  # do que foi pago, quanto foi juros, correção, seguros e taxas
    paid_confirmed: int = 0  # parcelas com valor conferido em extrato (o resto é estimado)
    interest_remaining: Decimal
    total_remaining: Decimal


class FinancingDetail(FinancingSummary):
    history: list[ScheduleRow]
    projection: list[ScheduleRow]


class ExtraSimulationIn(BaseModel):
    amount: PositiveMoney
    mode: ExtraMode = "term"
    date: dt.date | None = None  # padrão: hoje


class ExtraSimulationOut(BaseModel):
    amount: Decimal
    mode: ExtraMode
    base_end: dt.date | None
    new_end: dt.date | None
    months_saved: int
    base_payment: Decimal | None
    new_payment: Decimal | None
    interest_saved: Decimal
    total_saved: Decimal  # tudo o que deixa de pagar (juros, correção, seguros) − nada além disso


# ----------------------------------------------------------------- importação


class ImportEntry(BaseModel):
    kind: Literal["installment", "grace", "extra"]
    due_date: dt.date
    number: Annotated[int, Field(ge=0, le=999)] | None = None
    term: Annotated[int, Field(ge=1, le=999)] | None = None
    amortization: Decimal = Decimal("0")
    interest: Decimal = Decimal("0")
    correction: Decimal = Decimal("0")
    insurance: Decimal = Decimal("0")
    fees: Decimal = Decimal("0")
    total: Decimal = Decimal("0")
    balance_after: Decimal | None = None
    paid_on: dt.date | None = None
    paid_amount: Decimal | None = None
    index_factor: Decimal | None = None
    extra_mode: ExtraMode | None = None
    installments_reduced: int | None = None


class ImportContract(BaseModel):
    lender: str | None = None
    system: System
    principal: PositiveMoney
    annual_rate: Rate
    term_months: Annotated[int, Field(ge=1, le=600)]
    signed_on: dt.date | None = None
    first_due: dt.date | None = None
    index_name: str | None = None
    property_value: Money | None = None
    cet_pct: Decimal | None = None
    entries: Annotated[list[ImportEntry], Field(max_length=1200)]


class ImportPreviewOut(BaseModel):
    contract: ImportContract
    suggested_name: str
    index_monthly_pct: Decimal  # média do índice nos últimos meses do extrato
    monthly_fees: Decimal  # seguros + taxa da última prestação
    current_balance: Decimal | None
    installments_found: int
    paid_found: int
    extras_found: int
    match_id: uuid.UUID | None  # financiamento já cadastrado que parece ser o mesmo
    match_name: str | None
    warnings: list[str] = []


class ImportCommitIn(BaseModel):
    financing_id: uuid.UUID | None = None  # atualizar um existente
    name: Name
    index_monthly_pct: IndexPct
    monthly_fees: Money
    contract: ImportContract


class ImportCommitOut(BaseModel):
    financing_id: uuid.UUID
    created: bool
    entries_added: int
    entries_updated: int


# ----------------------------------------------------------------- quitar mais cedo


class PayoffIn(BaseModel):
    extra: Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)] = Decimal("0")
    selic: Annotated[Decimal, Field(gt=0, le=100)] | None = None  # % a.a.; vazio = Banco Central
    ir_pct: Annotated[Decimal, Field(ge=0, le=30)] = Decimal("15")
    use_fgts: bool = True


class PayoffScenarioOut(BaseModel):
    key: str
    title: str
    note: str
    end: dt.date | None
    months: int
    months_saved: int
    charges: Decimal
    earnings: Decimal
    net_cost: Decimal
    saved: Decimal  # vs. "como está"
    best: bool = False


class PayoffOut(BaseModel):
    selic: Decimal
    selic_source: Literal["bcb", "fallback", "manual"]
    net_rate: Decimal
    verdict: str
    fgts_balance: Decimal
    fgts_monthly: Decimal
    scenarios: list[PayoffScenarioOut]


class FgtsHolderIn(BaseModel):
    name: Name
    gross_salary: PositiveMoney
    balance: Money = Decimal("0")
    balance_date: dt.date | None = None


class FgtsHolderOut(FgtsHolderIn):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    monthly_deposit: Decimal
