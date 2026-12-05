"""Aprendizado por retroalimentação.

Toda vez que o usuário escolhe, confirma ou corrige a categoria de um lançamento,
``learn`` atualiza as regras do workspace:

- primeira vez que o estabelecimento aparece → cria regra ``exact``;
- mesma categoria de novo → confirma (confiança sobe);
- categoria diferente → corrige (a regra passa a apontar para a nova categoria);
- variações do mesmo nome com a mesma categoria → cria regra ``contains``
  (ex.: "uber trip" + "uberrides" → tudo que contém "uber").
"""

import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.accounts.visibility import in_scope
from app.modules.categories.models import Category
from app.modules.categories.seed import SYSTEM_CATEGORIES, system_category_id
from app.modules.categorization.engine import RuleBook, Suggestion, category_kind
from app.modules.categorization.models import CategorizationFeedback, CategorizationRule
from app.modules.categorization.normalizer import GENERIC_TOKENS, first_token, merchant_key
from app.modules.imports.parsing.enrich import keyword_hint
from app.modules.transactions.models import Transaction
from app.shared.errors import NotFound

INITIAL_CONFIDENCE = Decimal("0.700")
CONTAINS_CONFIDENCE = Decimal("0.650")
MIN_GENERALIZED_PREFIX = 4
_SYSTEM_SLUGS = {(kind, slug) for kind, slug, *_ in SYSTEM_CATEGORIES}


def _clamp(value: float) -> Decimal:
    return Decimal(str(round(max(0.0, min(0.99, value)), 3)))


async def load_book(session: AsyncSession, workspace_id: uuid.UUID) -> RuleBook:
    rows = await session.execute(
        select(CategorizationRule, Category.archived_at)
        .join(Category, Category.id == CategorizationRule.category_id)
        .where(CategorizationRule.workspace_id == workspace_id)
    )
    rules, inactive = [], set()
    for rule, archived_at in rows:
        rules.append(rule)
        if archived_at is not None:
            inactive.add(rule.category_id)
    return RuleBook(rules, inactive)


def keyword_suggestion(description: str, transaction_kind: str, hint: str | None = None) -> Suggestion | None:
    """Fallback fixo: dica do banco (ex.: categoria impressa na fatura Itaú) ou palavras-chave."""
    kind = category_kind(transaction_kind)
    if kind is None:
        return None
    slug = hint or keyword_hint(description, transaction_kind)
    if not slug or (kind, slug) not in _SYSTEM_SLUGS:
        return None
    return Suggestion(system_category_id(kind, slug), "keyword", 0.5)


def suggest(book: RuleBook, description: str, transaction_kind: str, hint: str | None = None) -> Suggestion | None:
    return book.suggest(description, transaction_kind) or keyword_suggestion(
        description, transaction_kind, hint
    )


def _common_prefix(a: str, b: str) -> str:
    size = 0
    for x, y in zip(a, b, strict=False):
        if x != y:
            break
        size += 1
    return a[:size]


def _generalize(
    session: AsyncSession,
    book: RuleBook,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID | None,
    kind: str,
    key: str,
    category_id: uuid.UUID,
) -> None:
    token = first_token(key)
    if token is None:
        return
    for other in book.exact_rules(kind):
        if other.pattern == key or other.category_id != category_id:
            continue
        other_token = first_token(other.pattern)
        if other_token is None:
            continue
        prefix = _common_prefix(token, other_token)
        if len(prefix) < MIN_GENERALIZED_PREFIX or prefix in GENERIC_TOKENS:
            continue
        # Não generaliza se outro estabelecimento com esse prefixo tem categoria diferente.
        conflict = any(
            r.category_id != category_id and r.pattern.startswith(prefix) for r in book.exact_rules(kind)
        )
        if conflict:
            continue
        existing = book.contains.get((kind, prefix))
        if existing is None:
            rule = CategorizationRule(
                workspace_id=workspace_id,
                match_type="contains",
                category_kind=kind,
                pattern=prefix,
                category_id=category_id,
                confirmations=2,
                corrections=0,
                hits=0,
                confidence=CONTAINS_CONFIDENCE,
                created_by=user_id,
            )
            session.add(rule)
            book.add(rule)
        elif existing.category_id == category_id:
            existing.confirmations += 1
            existing.confidence = _clamp(float(existing.confidence) + (1 - float(existing.confidence)) * 0.2)


def _penalize_contains(session: AsyncSession, book: RuleBook, kind: str, key: str, category_id: uuid.UUID) -> None:
    """Uma regra "contém" que teria sugerido outra categoria perde confiança."""
    for rule in book.matching_contains(kind, key):
        if rule.category_id == category_id:
            continue
        rule.corrections += 1
        rule.confidence = _clamp(float(rule.confidence) - 0.2)
        if rule.confidence < Decimal("0.3"):
            book.remove(rule)
            sync = session.sync_session
            if rule in sync.new:
                sync.expunge(rule)
            else:
                sync.delete(rule)


def learn(
    session: AsyncSession,
    book: RuleBook,
    *,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID | None,
    description: str,
    transaction_kind: str,
    category_id: uuid.UUID | None,
    suggested_category_id: uuid.UUID | None,
    transaction_id: uuid.UUID | None = None,
) -> str | None:
    """Registra a escolha do usuário. Retorna a ação (new/confirmed/corrected) ou None."""
    kind = category_kind(transaction_kind)
    key = merchant_key(description)[:120]
    if kind is None or not key or category_id is None:
        return None

    rule = book.exact.get((kind, key))
    if rule is None:
        rule = CategorizationRule(
            workspace_id=workspace_id,
            match_type="exact",
            category_kind=kind,
            pattern=key,
            category_id=category_id,
            confirmations=1,
            corrections=0,
            hits=0,
            confidence=INITIAL_CONFIDENCE,
            created_by=user_id,
        )
        session.add(rule)
        book.add(rule)
    elif rule.category_id == category_id:
        rule.confirmations += 1
        rule.confidence = _clamp(float(rule.confidence) + (1 - float(rule.confidence)) * 0.25)
    else:
        rule.corrections += 1
        rule.category_id = category_id
        rule.confidence = INITIAL_CONFIDENCE

    _penalize_contains(session, book, kind, key, category_id)
    _generalize(session, book, workspace_id, user_id, kind, key, category_id)

    if suggested_category_id is None:
        action = "new"
    elif suggested_category_id == category_id:
        action = "confirmed"
    else:
        action = "corrected"
    session.add(
        CategorizationFeedback(
            workspace_id=workspace_id,
            transaction_id=transaction_id,
            user_id=user_id,
            merchant_key=key,
            suggested_category_id=suggested_category_id,
            final_category_id=category_id,
            action=action,
        )
    )
    return action


def mark_used(suggestion: Suggestion | None) -> None:
    if suggestion is not None and suggestion.rule is not None:
        suggestion.rule.hits += 1
        suggestion.rule.last_used_at = dt.datetime.now(dt.UTC)


# --------------------------------------------------------------- operações


async def apply_to_uncategorized(session: AsyncSession, workspace_id: uuid.UUID) -> int:
    """Aplica as regras às transações ainda sem categoria."""
    book = await load_book(session, workspace_id)
    pending = await session.scalars(
        select(Transaction).where(
            in_scope(workspace_id),
            Transaction.deleted_at.is_(None),
            Transaction.category_id.is_(None),
            Transaction.kind.in_(["income", "expense", "refund"]),
        )
    )
    updated = 0
    for tx in pending:
        suggestion = suggest(book, tx.description, tx.kind)
        if suggestion is None:
            continue
        tx.category_id = suggestion.category_id
        tx.categorization_source = suggestion.source
        mark_used(suggestion)
        updated += 1
    await session.flush()
    return updated


async def list_rules(session: AsyncSession, workspace_id: uuid.UUID):
    rows = await session.execute(
        select(CategorizationRule, Category)
        .join(Category, Category.id == CategorizationRule.category_id)
        .where(CategorizationRule.workspace_id == workspace_id)
        .order_by(
            CategorizationRule.match_type.desc(),  # contains primeiro
            CategorizationRule.confirmations.desc(),
            CategorizationRule.pattern,
        )
    )
    return list(rows.all())


async def delete_rule(session: AsyncSession, workspace_id: uuid.UUID, rule_id: uuid.UUID) -> None:
    rule = await session.scalar(
        select(CategorizationRule).where(
            CategorizationRule.id == rule_id, CategorizationRule.workspace_id == workspace_id
        )
    )
    if rule is None:
        raise NotFound("Regra não encontrada.")
    await session.delete(rule)
    await session.flush()


async def stats(session: AsyncSession, workspace_id: uuid.UUID, days: int = 30) -> dict:
    since = dt.datetime.now(dt.UTC) - dt.timedelta(days=days)
    rules = await session.scalar(
        select(func.count()).select_from(CategorizationRule).where(
            CategorizationRule.workspace_id == workspace_id
        )
    )
    rows = await session.execute(
        select(CategorizationFeedback.action, func.count())
        .where(
            CategorizationFeedback.workspace_id == workspace_id,
            CategorizationFeedback.created_at >= since,
        )
        .group_by(CategorizationFeedback.action)
    )
    counts = {action: n for action, n in rows}
    confirmed, corrected = counts.get("confirmed", 0), counts.get("corrected", 0)
    judged = confirmed + corrected
    uncategorized = await session.scalar(
        select(func.count()).select_from(Transaction).where(
            in_scope(workspace_id),
            Transaction.deleted_at.is_(None),
            Transaction.category_id.is_(None),
            Transaction.kind.in_(["income", "expense", "refund"]),
        )
    )
    return {
        "rules": int(rules or 0),
        "confirmed": confirmed,
        "corrected": corrected,
        "learned": counts.get("new", 0),
        "accuracy": round(confirmed / judged, 3) if judged else None,
        "uncategorized": int(uncategorized or 0),
        "days": days,
    }


def describe_key(description: str) -> str:
    return merchant_key(description)
