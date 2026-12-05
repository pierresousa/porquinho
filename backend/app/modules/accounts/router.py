import uuid

from sqlalchemy import select

from fastapi import APIRouter, Response, status

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.accounts import balances, service
from app.modules.accounts.models import AccountBalance
from app.modules.accounts.schemas import (
    AccountBalanceOut,
    AccountIn,
    AccountOut,
    AccountUpdate,
    BalanceIn,
    GapOut,
    SharesIn,
    SnapshotOut,
)
from app.shared.errors import InvalidInput, NotFound

router = APIRouter(prefix="/accounts", tags=["accounts"])


@router.get("", response_model=list[AccountOut])
async def list_accounts(ctx: CurrentWorkspace, session: DbSession, include_archived: bool = False):
    accounts = await service.list_accounts(session, ctx.workspace.id, include_archived)
    return await service.to_out(session, accounts, ctx.workspace.id)


def _brl(v) -> str:
    return "R$ " + f"{abs(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _balance_out(v: balances.AccountBalanceView) -> AccountBalanceOut:
    def text(g: balances.Gap) -> str:
        period = f"entre {g.date_from:%d/%m/%Y} e {g.date_to:%d/%m/%Y}"
        if g.diff > 0:
            return (f"O saldo de {g.date_to:%d/%m} está {_brl(g.diff)} acima do que os lançamentos explicam {period}: "
                    "falta alguma entrada ou há alguma saída duplicada.")
        return (f"O saldo de {g.date_to:%d/%m} está {_brl(g.diff)} abaixo do que os lançamentos explicam {period}: "
                "falta alguma saída (extrato não importado?) ou há alguma entrada duplicada.")

    return AccountBalanceOut(
        account_id=v.account.id, account_name=v.account.name, estimate=v.estimate, as_of=v.as_of,
        snapshots=[SnapshotOut(id=s.id, date=s.date, amount=s.amount, source=s.source) for s in v.snapshots],
        gaps=[GapOut(date_from=g.date_from, date_to=g.date_to, expected=g.expected, reported=g.reported,
                     diff=g.diff, text=text(g)) for g in v.gaps],
    )


@router.get("/balances", response_model=list[AccountBalanceOut], summary="Saldo das contas correntes e dinheiro")
async def list_balances(ctx: CurrentWorkspace, session: DbSession) -> list[AccountBalanceOut]:
    return [_balance_out(v) for v in await balances.workspace_views(session, ctx.workspace.id)]


@router.post("/{account_id}/balances", response_model=AccountBalanceOut, status_code=status.HTTP_201_CREATED,
             summary="Informar o saldo da conta num dia")
async def add_balance(account_id: uuid.UUID, payload: BalanceIn, ctx: CurrentWorkspace,
                      session: DbSession) -> AccountBalanceOut:
    account = await service.get_account(session, ctx.workspace.id, account_id)
    if account.type not in balances.TRACKED:
        raise InvalidInput("Saldo só vale para conta corrente e dinheiro. No cartão, o que importa é a fatura.")
    existing = await session.scalar(select(AccountBalance).where(
        AccountBalance.account_id == account.id, AccountBalance.date == payload.date,
        AccountBalance.source == "manual"))
    if existing:
        existing.amount = payload.amount
    else:
        session.add(AccountBalance(account_id=account.id, date=payload.date, amount=payload.amount, source="manual",
                                   created_by=ctx.user.id))
    await session.commit()
    return _balance_out(await balances.view(session, account))


@router.delete("/{account_id}/balances/{balance_id}", response_model=AccountBalanceOut)
async def delete_balance(account_id: uuid.UUID, balance_id: uuid.UUID, ctx: CurrentWorkspace,
                         session: DbSession) -> AccountBalanceOut:
    account = await service.get_account(session, ctx.workspace.id, account_id)
    snap = await session.get(AccountBalance, balance_id)
    if snap is None or snap.account_id != account.id:
        raise NotFound("Saldo não encontrado.")
    await session.delete(snap)
    await session.commit()
    return _balance_out(await balances.view(session, account))


@router.post("", response_model=AccountOut, status_code=status.HTTP_201_CREATED)
async def create_account(payload: AccountIn, ctx: CurrentWorkspace, session: DbSession):
    account = await service.create_account(session, ctx.workspace.id, ctx.user.id, payload)
    await session.commit()
    return (await service.to_out(session, [account]))[0]


@router.patch("/{account_id}", response_model=AccountOut)
async def update_account(
    account_id: uuid.UUID, payload: AccountUpdate, ctx: CurrentWorkspace, session: DbSession
):
    # Limite e vencimento do cartão podem ser ajustados de qualquer lugar; o resto, só onde a conta mora.
    card_only = set(payload.model_dump(exclude_unset=True)) <= {"card_limit", "card_due_day"}
    account = await service.get_account(session, ctx.workspace.id, account_id, home_only=not card_only)
    await service.update_account(session, account, payload)
    await session.commit()
    return (await service.to_out(session, [account], ctx.workspace.id))[0]


@router.put("/{account_id}/shares", response_model=AccountOut,
            summary="Grupos onde a conta também aparece (só o titular)")
async def set_shares(account_id: uuid.UUID, payload: SharesIn, ctx: CurrentWorkspace, session: DbSession):
    account = await service.get_account(session, ctx.workspace.id, account_id)
    await service.set_shares(session, account, ctx.user.id, payload.workspace_ids)
    await session.commit()
    return (await service.to_out(session, [account], ctx.workspace.id))[0]


@router.delete("/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
async def archive_account(account_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession):
    account = await service.get_account(session, ctx.workspace.id, account_id, home_only=True)
    await service.archive_account(session, account)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
