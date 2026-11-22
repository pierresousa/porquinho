import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.categorization import service
from app.modules.categorization.schemas import ApplyOut, RuleOut, StatsOut, SuggestionOut
from app.modules.transactions.schemas import CategoryRef, TransactionKind

router = APIRouter(prefix="/categorization", tags=["categorization"])


@router.get("/suggest", response_model=SuggestionOut, summary="Sugere a categoria para uma descrição")
async def suggest(
    ctx: CurrentWorkspace,
    session: DbSession,
    description: Annotated[str, Query(min_length=1, max_length=500)],
    kind: TransactionKind = "expense",
) -> SuggestionOut:
    book = await service.load_book(session, ctx.workspace.id)
    s = service.suggest(book, description, kind)
    if s is None:
        return SuggestionOut(category_id=None, source=None, confidence=None)
    return SuggestionOut(category_id=s.category_id, source=s.source, confidence=s.confidence)


@router.post("/apply", response_model=ApplyOut, summary="Aplica as regras às transações sem categoria")
async def apply(ctx: CurrentWorkspace, session: DbSession) -> ApplyOut:
    updated = await service.apply_to_uncategorized(session, ctx.workspace.id)
    await session.commit()
    return ApplyOut(updated=updated)


@router.get("/rules", response_model=list[RuleOut])
async def list_rules(ctx: CurrentWorkspace, session: DbSession) -> list[RuleOut]:
    return [
        RuleOut(
            id=rule.id,
            match_type=rule.match_type,
            category_kind=rule.category_kind,
            pattern=rule.pattern,
            category=CategoryRef(id=cat.id, name=cat.name, icon=cat.icon, color=cat.color),
            confirmations=rule.confirmations,
            corrections=rule.corrections,
            hits=rule.hits,
            confidence=float(rule.confidence),
            last_used_at=rule.last_used_at,
        )
        for rule, cat in await service.list_rules(session, ctx.workspace.id)
    ]


@router.delete("/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_rule(rule_id: uuid.UUID, ctx: CurrentWorkspace, session: DbSession):
    await service.delete_rule(session, ctx.workspace.id, rule_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/stats", response_model=StatsOut)
async def stats(ctx: CurrentWorkspace, session: DbSession) -> StatsOut:
    return StatsOut(**await service.stats(session, ctx.workspace.id))
