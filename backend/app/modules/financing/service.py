"""Financiamentos: cadastro manual, importação do extrato do banco e projeção das prestações."""

import datetime as dt
import uuid
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import and_, false, or_, select
from starlette.concurrency import run_in_threadpool
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.deps import WorkspaceContext
from app.modules.financing import payoff
from app.modules.financing import engine, parsers, sicoob
from app.modules.financing.engine import Extra, Row, State, q
from app.modules.financing.models import FgtsHolder, Financing, FinancingEntry
from app.modules.financing.schemas import (
    ExtraIn,
    ExtraSimulationIn,
    FgtsHolderIn,
    FgtsHolderOut,
    PayoffIn,
    PayoffOut,
    PayoffScenarioOut,
    ExtraSimulationOut,
    FinancingDetail,
    FinancingIn,
    FinancingSummary,
    FinancingUpdate,
    ImportCommitIn,
    ImportCommitOut,
    ImportContract,
    ImportEntry,
    ImportPreviewOut,
    ScheduleRow,
)
from app.modules.imports.parsing.pdf import page_texts, with_pdf
from app.modules.imports.parsing.types import PasswordRequired, StatementError
from app.shared.errors import InvalidInput, NotFound, PasswordRequiredError

ZERO = Decimal("0.00")
INDEX_SAMPLE = 3


# ----------------------------------------------------------------- cálculo


@dataclass
class Evolution:
    history: list[ScheduleRow]
    projection: list[ScheduleRow]
    today_state: State
    estimated: bool
    last_statement: dt.date | None


def _row(r: Row, status: str) -> ScheduleRow:
    return ScheduleRow(
        kind=r.kind,
        status=status,
        number=r.number,
        due_date=r.due_date,
        amortization=r.amortization,
        interest=r.interest,
        correction=r.correction,
        fees=r.fees,
        total=r.total,
        balance_after=r.balance_after,
        paid_on=None,
        paid_amount=None,
    )


def _entry_row(e: FinancingEntry) -> ScheduleRow:
    return ScheduleRow(
        kind=e.kind,
        status="paid" if (e.paid_on or e.kind == "extra") else "estimated",
        number=e.number,
        due_date=e.due_date,
        amortization=e.amortization,
        interest=e.interest,
        correction=e.correction,
        fees=q(e.insurance + e.fees),
        total=e.total,
        balance_after=e.balance_after,
        paid_on=e.paid_on,
        paid_amount=e.paid_amount,
        entry_id=e.id,
        removable=e.source == "manual",
    )


def evolve(f: Financing, today: dt.date | None = None) -> Evolution:
    today = today or dt.date.today()
    params = dict(
        system=f.system,
        annual_rate=f.annual_rate,
        index_monthly_pct=f.index_monthly_pct,
        monthly_fees=f.monthly_fees,
    )
    imported = [e for e in f.entries if e.source == "import"]
    manual_extras = [e for e in f.entries if e.source == "manual" and e.kind == "extra"]
    installments = [e for e in imported if e.kind == "installment" and e.number]

    history: list[ScheduleRow] = []
    last_statement: dt.date | None = None
    if installments:
        last = max(installments, key=lambda e: e.number)
        with_balance = [e for e in imported if e.balance_after is not None]
        latest = max(with_balance, key=lambda e: (e.due_date, e.kind == "extra"))
        last_statement = latest.due_date
        state = State(
            balance=latest.balance_after,
            remaining=max(0, (last.term or f.term_months) - last.number),
            next_due=engine.add_months(last.due_date, 1),
            next_number=last.number + 1,
        )
        history.extend(_entry_row(e) for e in sorted(imported, key=lambda e: (e.due_date, e.kind == "extra")))
        # Amortizações manuais só valem depois do último extrato (as anteriores já estão nele).
        pending = [e for e in manual_extras if e.due_date > last_statement]
    else:
        state = State(balance=f.principal, remaining=f.term_months, next_due=f.first_due, next_number=1)
        pending = manual_extras

    extras = [Extra(e.due_date, e.total, e.extra_mode or "term") for e in pending]
    past = [x for x in extras if x.date <= today]
    future = [x for x in extras if x.date > today]
    manual_by_key = {(e.due_date, q(e.total)): e for e in pending}

    est_rows, today_state = engine.run(state, extras=past, until=today, **params)
    for r in est_rows:
        row = _row(r, "estimated")
        if r.kind == "extra":
            entry = manual_by_key.get((r.due_date, r.total))
            row.status = "paid"
            row.paid_on = r.due_date
            row.paid_amount = r.total
            if entry is not None:
                row.entry_id, row.removable = entry.id, True
        history.append(row)

    proj_rows, _ = engine.run(today_state, extras=future, **params)
    projection = []
    for r in proj_rows:
        row = _row(r, "projected")
        if r.kind == "extra":
            entry = manual_by_key.get((r.due_date, r.total))
            if entry is not None:
                row.entry_id, row.removable = entry.id, True
        projection.append(row)

    return Evolution(
        history=history,
        projection=projection,
        today_state=today_state,
        estimated=any(r.kind == "installment" for r in est_rows),
        last_statement=last_statement,
    )


def summarize(f: Financing, evo: Evolution) -> FinancingSummary:
    installments = [r for r in evo.projection if r.kind == "installment"]
    paid_rows = [r for r in evo.history if r.kind in ("installment", "extra")]
    paid_so_far = sum(
        ((r.paid_amount if r.paid_amount is not None else r.total) for r in paid_rows), ZERO
    )
    balance = evo.today_state.balance
    principal = f.principal or Decimal("1")
    paid_inst = [r for r in paid_rows if r.kind == "installment"]
    paid_extra = [r for r in paid_rows if r.kind == "extra"]
    inst_total = sum(((r.paid_amount if r.paid_amount is not None else r.total) for r in paid_inst), ZERO)
    extra_total = sum(((r.paid_amount if r.paid_amount is not None else r.total) for r in paid_extra), ZERO)
    paid_principal = max(ZERO, f.principal - balance)
    return FinancingSummary(
        id=f.id,
        name=f.name,
        lender=f.lender,
        system=f.system,
        principal=f.principal,
        annual_rate=f.annual_rate,
        term_months=f.term_months,
        first_due=f.first_due,
        signed_on=f.signed_on,
        index_name=f.index_name,
        index_monthly_pct=f.index_monthly_pct,
        monthly_fees=f.monthly_fees,
        property_value=f.property_value,
        down_payment=f.down_payment,
        asset_value=f.property_value or ((f.down_payment + f.principal) if f.down_payment else None),
        total_cost=q((f.down_payment or ZERO) + paid_so_far + sum((r.total for r in installments), ZERO)),
        cet_pct=f.cet_pct,
        source=f.source,
        notes=f.notes,
        is_active=f.is_active,
        current_balance=balance,
        balance_estimated=evo.estimated or evo.last_statement is None,
        last_statement_date=evo.last_statement,
        paid_installments=evo.today_state.next_number - 1,
        remaining_installments=evo.today_state.remaining,
        next_due=installments[0].due_date if installments else None,
        next_payment=installments[0].total if installments else None,
        end_date=installments[-1].due_date if installments else None,
        amortized_pct=max(ZERO, min(Decimal("1"), (principal - balance) / principal)).quantize(Decimal("0.0001")),
        paid_so_far=q(paid_so_far),
        paid_installments_total=q(inst_total),
        paid_extras_total=q(extra_total),
        paid_principal=q(paid_principal),
        paid_charges=q(max(ZERO, paid_so_far - paid_principal)),
        paid_confirmed=sum(1 for r in paid_inst if r.status == "paid"),
        interest_remaining=q(sum((r.interest + r.correction for r in installments), ZERO)),
        total_remaining=q(sum((r.total for r in installments), ZERO)),
    )


def detail(f: Financing, today: dt.date | None = None) -> FinancingDetail:
    evo = evolve(f, today)
    return FinancingDetail(**summarize(f, evo).model_dump(), history=evo.history, projection=evo.projection)


def simulate_extra(f: Financing, data: ExtraSimulationIn, today: dt.date | None = None) -> ExtraSimulationOut:
    today = today or dt.date.today()
    evo = evolve(f, today)
    when = max(data.date or today, today)
    params = dict(system=f.system, annual_rate=f.annual_rate, index_monthly_pct=f.index_monthly_pct,
                  monthly_fees=f.monthly_fees)
    if data.amount >= evo.today_state.balance:
        raise InvalidInput("O valor quita o financiamento inteiro — use um valor menor que o saldo devedor.")
    base, _ = engine.run(evo.today_state, **params)
    new, _ = engine.run(evo.today_state, extras=[Extra(when, data.amount, data.mode)], **params)
    base_inst = [r for r in base if r.kind == "installment"]
    new_inst = [r for r in new if r.kind == "installment"]
    after = [r for r in new_inst if r.due_date > when]
    base_after = [r for r in base_inst if r.due_date > when]
    base_cost = sum((r.interest + r.correction + r.fees for r in base_inst), ZERO)
    new_cost = sum((r.interest + r.correction + r.fees for r in new_inst), ZERO)
    return ExtraSimulationOut(
        amount=data.amount,
        mode=data.mode,
        base_end=base_inst[-1].due_date if base_inst else None,
        new_end=new_inst[-1].due_date if new_inst else None,
        months_saved=len(base_inst) - len(new_inst),
        base_payment=base_after[0].total if base_after else None,
        new_payment=after[0].total if after else None,
        interest_saved=q(sum((r.interest for r in base_inst), ZERO) - sum((r.interest for r in new_inst), ZERO)),
        total_saved=q(base_cost - new_cost),
    )


async def monthly_payments(session: AsyncSession, workspace_id: uuid.UUID, today: dt.date | None = None) -> dict[str, Decimal]:
    """Prestações futuras de todos os financiamentos ativos, por mês (YYYY-MM)."""
    totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for f in await _load_all(session, workspace_id, active_only=True):
        for r in evolve(f, today).projection:
            if r.kind == "installment":
                totals[r.due_date.strftime("%Y-%m")] += r.total
    return dict(totals)


# ---------------------------------------------------------------- CRUD


async def _load_all(session: AsyncSession, workspace_id: uuid.UUID, active_only: bool = False) -> list[Financing]:
    stmt = (
        select(Financing)
        .options(selectinload(Financing.entries))
        .where(Financing.workspace_id == workspace_id)
        .order_by(Financing.is_active.desc(), Financing.created_at)
    )
    if active_only:
        stmt = stmt.where(Financing.is_active.is_(True))
    return list(await session.scalars(stmt))


async def list_summaries(session: AsyncSession, workspace_id: uuid.UUID) -> list[FinancingSummary]:
    return [summarize(f, evolve(f)) for f in await _load_all(session, workspace_id)]


async def get(session: AsyncSession, workspace_id: uuid.UUID, financing_id: uuid.UUID) -> Financing:
    f = await session.scalar(
        select(Financing)
        .options(selectinload(Financing.entries))
        .where(Financing.id == financing_id, Financing.workspace_id == workspace_id)
    )
    if f is None:
        raise NotFound("Financiamento não encontrado.")
    return f


async def create(session: AsyncSession, ctx: WorkspaceContext, data: FinancingIn) -> Financing:
    f = Financing(workspace_id=ctx.workspace.id, created_by=ctx.user.id, source="manual", is_active=True,
                  **data.model_dump())
    session.add(f)
    await session.flush()
    return await get(session, ctx.workspace.id, f.id)


CONTRACT_FIELDS = {"system", "principal", "annual_rate", "term_months", "first_due"}


async def update(session: AsyncSession, f: Financing, data: FinancingUpdate) -> Financing:
    changes = data.model_dump(exclude_unset=True)
    for required in ("name", "system", "principal", "annual_rate", "term_months", "first_due",
                     "index_monthly_pct", "monthly_fees", "is_active"):
        if required in changes and changes[required] is None:
            raise InvalidInput("Preencha todos os campos obrigatórios.")
    for name, value in changes.items():
        setattr(f, name, value)
    await session.flush()
    return f


async def remove(session: AsyncSession, f: Financing) -> None:
    await session.delete(f)
    await session.flush()


async def add_extra(session: AsyncSession, f: Financing, data: ExtraIn) -> None:
    key = f"extra:{data.date.isoformat()}:{data.amount}"
    if any(e.key == key for e in f.entries):
        raise InvalidInput("Essa amortização já foi registrada.")
    f.entries.append(
        FinancingEntry(
            key=key, kind="extra", source="manual", due_date=data.date, amortization=data.amount,
            interest=ZERO, correction=ZERO, insurance=ZERO, fees=ZERO, total=data.amount,
            paid_on=data.date if data.date <= dt.date.today() else None,
            paid_amount=data.amount, extra_mode=data.mode,
        )
    )
    await session.flush()


async def remove_entry(session: AsyncSession, f: Financing, entry_id: uuid.UUID) -> None:
    entry = next((e for e in f.entries if e.id == entry_id), None)
    if entry is None:
        raise NotFound("Lançamento não encontrado.")
    if entry.source != "manual":
        raise InvalidInput("Lançamentos importados do extrato não podem ser removidos um a um.")
    f.entries.remove(entry)
    await session.flush()


# ------------------------------------------------------------ importação


def _parse(data: bytes, password: str | None) -> sicoob.ParsedFinancing:
    def read(pdf) -> sicoob.ParsedFinancing:
        return parsers.parse(page_texts(pdf))

    if not data.startswith(b"%PDF"):
        raise StatementError("Envie o extrato do financiamento em PDF.")
    return with_pdf(data, password, read)


def _estimates(contract: ImportContract) -> tuple[Decimal, Decimal, Decimal | None]:
    inst = sorted((e for e in contract.entries if e.kind == "installment"), key=lambda e: e.due_date)
    factors = [e.index_factor for e in inst if e.index_factor][-INDEX_SAMPLE:]
    index_pct = (
        ((sum(factors, Decimal(0)) / len(factors)) - 1) * 100 if factors else Decimal(0)
    ).quantize(Decimal("0.0001"))
    fees = q(inst[-1].insurance + inst[-1].fees) if inst else ZERO
    with_balance = [e for e in contract.entries if e.balance_after is not None]
    balance = max(with_balance, key=lambda e: (e.due_date, e.kind == "extra")).balance_after if with_balance else None
    return index_pct, fees, balance


async def preview_import(
    session: AsyncSession, workspace_id: uuid.UUID, data: bytes, password: str | None
) -> ImportPreviewOut:
    try:
        parsed = await run_in_threadpool(_parse, data, password)
    except PasswordRequired as exc:
        raise PasswordRequiredError(str(exc)) from None
    except StatementError as exc:
        raise InvalidInput(str(exc)) from None
    contract = ImportContract(
        lender=parsed.lender,
        system=parsed.system,
        principal=parsed.principal,
        annual_rate=parsed.annual_rate,
        term_months=parsed.term_months,
        signed_on=parsed.signed_on,
        first_due=parsed.first_due,
        index_name=parsed.index_name,
        property_value=parsed.property_value,
        cet_pct=parsed.cet_pct,
        entries=[ImportEntry(**e.__dict__) for e in parsed.entries],
    )
    index_pct, fees, balance = _estimates(contract)
    # Mesmo contrato: mesmo banco e (assinatura + valor) ou (1ª prestação + prazo). O valor financiado
    # da Caixa é estimado e muda um pouco a cada extrato, então o 2º critério é o que vale ali.
    same_signature = (
        and_(Financing.signed_on == parsed.signed_on, Financing.principal == parsed.principal)
        if parsed.signed_on
        else false()
    )
    same_schedule = and_(Financing.first_due == parsed.first_due, Financing.term_months == parsed.term_months)
    match = await session.scalar(
        select(Financing)
        .where(Financing.workspace_id == workspace_id, Financing.lender == parsed.lender)
        .where(or_(same_signature, same_schedule))
        .limit(1)
    )
    installments = [e for e in contract.entries if e.kind == "installment"]
    return ImportPreviewOut(
        contract=contract,
        suggested_name=(
            "Financiamento imobiliário"
            if parsed.property_value or parsed.lender == "Caixa"
            else "Financiamento"
        ),
        warnings=parsed.warnings,
        index_monthly_pct=index_pct,
        monthly_fees=fees,
        current_balance=balance,
        installments_found=len(installments),
        paid_found=sum(1 for e in installments if e.paid_on),
        extras_found=sum(1 for e in contract.entries if e.kind == "extra"),
        match_id=match.id if match else None,
        match_name=match.name if match else None,
    )


def _entry_key(e: ImportEntry) -> str:
    if e.kind == "extra":
        return f"extra:{e.due_date.isoformat()}:{q(e.total)}"
    return f"{e.kind}:{e.number}"


async def commit_import(session: AsyncSession, ctx: WorkspaceContext, payload: ImportCommitIn) -> ImportCommitOut:
    c = payload.contract
    if not any(e.kind == "installment" for e in c.entries):
        raise InvalidInput("O extrato não tem prestações.")
    created = payload.financing_id is None
    if created:
        f = Financing(workspace_id=ctx.workspace.id, created_by=ctx.user.id, is_active=True)
        f.entries = []
        session.add(f)
    else:
        f = await get(session, ctx.workspace.id, payload.financing_id)

    first_installment = min((e for e in c.entries if e.kind == "installment"), key=lambda e: e.due_date)
    f.name = payload.name
    f.lender = c.lender
    f.system = c.system
    f.principal = c.principal
    f.annual_rate = c.annual_rate
    f.term_months = c.term_months
    f.signed_on = c.signed_on
    f.first_due = c.first_due or first_installment.due_date
    f.index_name = c.index_name
    f.property_value = c.property_value
    f.cet_pct = c.cet_pct
    f.index_monthly_pct = payload.index_monthly_pct
    f.monthly_fees = payload.monthly_fees
    f.source = "import"

    existing = {e.key: e for e in f.entries}
    added = updated = 0
    for item in c.entries:
        key = _entry_key(item)
        values = item.model_dump()
        entry = existing.get(key)
        if entry is None:
            f.entries.append(FinancingEntry(key=key, source="import", **values))
            added += 1
        else:
            changed = False
            for name, value in values.items():
                if getattr(entry, name) != value:
                    setattr(entry, name, value)
                    changed = True
            entry.source = "import"
            updated += int(changed)
    await session.flush()
    return ImportCommitOut(financing_id=f.id, created=created, entries_added=added, entries_updated=updated)


# ----------------------------------------------------------------- quitar mais cedo / FGTS


async def list_fgts(session: AsyncSession, workspace_id: uuid.UUID) -> list[FgtsHolder]:
    return list(await session.scalars(select(FgtsHolder).where(FgtsHolder.workspace_id == workspace_id)
                                      .order_by(FgtsHolder.name)))


def fgts_out(h: FgtsHolder) -> FgtsHolderOut:
    return FgtsHolderOut(id=h.id, name=h.name, gross_salary=h.gross_salary, balance=h.balance,
                         balance_date=h.balance_date, monthly_deposit=q(h.gross_salary * payoff.FGTS_FACTOR))


async def save_fgts(session: AsyncSession, workspace_id: uuid.UUID, data: FgtsHolderIn,
                    holder_id: uuid.UUID | None = None) -> None:
    if holder_id:
        h = await session.get(FgtsHolder, holder_id)
        if h is None or h.workspace_id != workspace_id:
            raise NotFound("Pessoa não encontrada.")
        for k, v in data.model_dump().items():
            setattr(h, k, v)
    else:
        session.add(FgtsHolder(workspace_id=workspace_id, **data.model_dump()))
    await session.flush()


async def delete_fgts(session: AsyncSession, workspace_id: uuid.UUID, holder_id: uuid.UUID) -> None:
    h = await session.get(FgtsHolder, holder_id)
    if h is None or h.workspace_id != workspace_id:
        raise NotFound("Pessoa não encontrada.")
    await session.delete(h)
    await session.flush()


async def payoff_strategies(session: AsyncSession, f: Financing, data: PayoffIn,
                            today: dt.date | None = None) -> PayoffOut:
    evo = evolve(f, today)
    if evo.today_state.balance <= 0 or evo.today_state.remaining <= 0:
        raise InvalidInput("Este financiamento já está quitado.")
    if data.selic is not None:
        selic, source = data.selic, "manual"
    else:
        selic, source = await payoff.current_selic()
    holders = await list_fgts(session, f.workspace_id) if data.use_fgts else []
    fgts_balance = sum((h.balance for h in holders), ZERO)
    fgts_monthly = q(sum((h.gross_salary * payoff.FGTS_FACTOR for h in holders), ZERO))
    scenarios = payoff.compare(f, evo.today_state, data.extra, selic, data.ir_pct,
                               (fgts_balance, fgts_monthly) if holders else None)
    base = scenarios[0]
    best = min(scenarios, key=lambda s: s.net_cost)
    return PayoffOut(
        selic=selic, selic_source=source, net_rate=(selic * (1 - data.ir_pct / 100)).quantize(Decimal("0.01")),
        verdict=payoff.verdict(f, selic, data.ir_pct), fgts_balance=q(fgts_balance), fgts_monthly=fgts_monthly,
        scenarios=[
            PayoffScenarioOut(key=s.key, title=s.title, note=s.note, end=s.end, months=s.months,
                              months_saved=base.months - s.months, charges=s.charges, earnings=s.earnings,
                              net_cost=s.net_cost, saved=q(base.net_cost - s.net_cost),
                              best=s is best and len(scenarios) > 1)
            for s in scenarios
        ],
    )
