import uuid

from fastapi import APIRouter, Response, status

from app.core.config import get_settings
from app.core.deps import CurrentUser, CurrentWorkspace, DbSession
from app.modules.splits import service
from app.modules.splits.schemas import (
    ExpenseIn,
    HouseholdIn,
    InviteOut,
    InvitePublicOut,
    JoinOptionOut,
    PaymentIn,
    SplitDetail,
    SplitIn,
    SplitSummary,
    SplitUpdate,
)

router = APIRouter(prefix="/splits", tags=["splits"])
invites_router = APIRouter(prefix="/split-invites", tags=["splits"])


@router.get("", response_model=list[SplitSummary], summary="Divisões das quais você participa")
async def list_splits(user: CurrentUser, session: DbSession) -> list[SplitSummary]:
    return await service.list_splits(session, user)


@router.get("/join-options", response_model=list[JoinOptionOut], summary="Grupos de família para entrar como família")
async def join_options(user: CurrentUser, session: DbSession) -> list[JoinOptionOut]:
    return await service.join_options(session, user)


@router.post("", response_model=SplitDetail, status_code=status.HTTP_201_CREATED)
async def create(payload: SplitIn, ctx: CurrentWorkspace, session: DbSession) -> SplitDetail:
    group = await service.create(session, ctx.user, ctx.workspace, payload)
    await session.commit()
    return await service.detail(session, ctx.user, group.id)


@router.get("/{split_id}", response_model=SplitDetail)
async def get_split(split_id: uuid.UUID, user: CurrentUser, session: DbSession) -> SplitDetail:
    return await service.detail(session, user, split_id)


@router.patch("/{split_id}", response_model=SplitDetail)
async def update(split_id: uuid.UUID, payload: SplitUpdate, user: CurrentUser, session: DbSession) -> SplitDetail:
    await service.update(session, user, split_id, payload)
    await session.commit()
    return await service.detail(session, user, split_id)


@router.delete("/{split_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete(split_id: uuid.UUID, user: CurrentUser, session: DbSession) -> Response:
    await service.delete(session, user, split_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch("/{split_id}/participants/{participant_id}", response_model=SplitDetail)
async def update_household(
    split_id: uuid.UUID, participant_id: uuid.UUID, payload: HouseholdIn, user: CurrentUser, session: DbSession
) -> SplitDetail:
    await service.update_household(session, user, split_id, participant_id, payload)
    await session.commit()
    return await service.detail(session, user, split_id)


@router.delete("/{split_id}/participants/{participant_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_participant(
    split_id: uuid.UUID, participant_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> Response:
    await service.remove_participant(session, user, split_id, participant_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{split_id}/expenses", response_model=SplitDetail, status_code=status.HTTP_201_CREATED)
async def add_expense(split_id: uuid.UUID, payload: ExpenseIn, user: CurrentUser, session: DbSession) -> SplitDetail:
    await service.add_expense(session, user, split_id, payload)
    await session.commit()
    return await service.detail(session, user, split_id)


@router.put("/{split_id}/expenses/{expense_id}", response_model=SplitDetail)
async def update_expense(
    split_id: uuid.UUID, expense_id: uuid.UUID, payload: ExpenseIn, user: CurrentUser, session: DbSession
) -> SplitDetail:
    await service.update_expense(session, user, split_id, expense_id, payload)
    await session.commit()
    return await service.detail(session, user, split_id)


@router.delete("/{split_id}/expenses/{expense_id}", response_model=SplitDetail)
async def delete_expense(
    split_id: uuid.UUID, expense_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> SplitDetail:
    await service.delete_expense(session, user, split_id, expense_id)
    await session.commit()
    return await service.detail(session, user, split_id)


@router.post("/{split_id}/payments", response_model=SplitDetail, status_code=status.HTTP_201_CREATED)
async def add_payment(split_id: uuid.UUID, payload: PaymentIn, user: CurrentUser, session: DbSession) -> SplitDetail:
    await service.add_payment(session, user, split_id, payload)
    await session.commit()
    return await service.detail(session, user, split_id)


@router.delete("/{split_id}/payments/{payment_id}", response_model=SplitDetail)
async def delete_payment(
    split_id: uuid.UUID, payment_id: uuid.UUID, user: CurrentUser, session: DbSession
) -> SplitDetail:
    await service.delete_payment(session, user, split_id, payment_id)
    await session.commit()
    return await service.detail(session, user, split_id)


@router.post("/{split_id}/invites", response_model=InviteOut, status_code=status.HTTP_201_CREATED,
             summary="Link de convite só para esta divisão (não dá acesso ao workspace)")
async def create_invite(split_id: uuid.UUID, user: CurrentUser, session: DbSession) -> InviteOut:
    invite, raw = await service.create_invite(session, user, split_id)
    await session.commit()
    return InviteOut(token=raw, expires_at=invite.expires_at, url=f"{get_settings().app_url}/divisao/convite/{raw}")


@invites_router.get("/{token}", response_model=InvitePublicOut, summary="Dados públicos do convite")
async def invite_info(token: str, session: DbSession) -> InvitePublicOut:
    return await service.invite_public(session, token)


@invites_router.post("/{token}/accept", response_model=SplitDetail)
async def accept(token: str, payload: HouseholdIn, user: CurrentUser, session: DbSession) -> SplitDetail:
    group = await service.accept_invite(session, user, token, payload)
    await session.commit()
    return await service.detail(session, user, group.id)
