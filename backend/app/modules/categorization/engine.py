"""Motor de sugestão de categoria (em memória, sobre as regras do workspace).

Ordem de prioridade:
1. regra ``exact``   — a chave do estabelecimento já foi categorizada antes;
2. regra ``contains`` — o nome contém um padrão generalizado (ex.: "uber");
3. ``similarity``     — chave parecida (trigramas) com uma regra exata;
4. ``keyword``        — palavras-chave fixas / categoria sugerida pelo banco.
"""

import uuid
from dataclasses import dataclass

from app.modules.categorization.models import CategorizationRule
from app.modules.categorization.normalizer import merchant_key, similarity

MIN_EXACT_CONFIDENCE = 0.4
MIN_CONTAINS_CONFIDENCE = 0.5
MIN_SIMILARITY = 0.55


def category_kind(transaction_kind: str) -> str | None:
    if transaction_kind == "income":
        return "income"
    if transaction_kind in {"expense", "refund"}:
        return "expense"
    return None  # transferências e pagamento de fatura não têm categoria


@dataclass(frozen=True)
class Suggestion:
    category_id: uuid.UUID
    source: str  # rule_exact | rule_contains | similarity | keyword
    confidence: float
    rule: CategorizationRule | None = None


class RuleBook:
    def __init__(
        self,
        rules: list[CategorizationRule],
        inactive_category_ids: set[uuid.UUID] | None = None,
    ) -> None:
        self.inactive = inactive_category_ids or set()
        self.exact: dict[tuple[str, str], CategorizationRule] = {}
        self.contains: dict[tuple[str, str], CategorizationRule] = {}
        for rule in rules:
            self.add(rule)

    def add(self, rule: CategorizationRule) -> None:
        target = self.exact if rule.match_type == "exact" else self.contains
        target[(rule.category_kind, rule.pattern)] = rule

    def remove(self, rule: CategorizationRule) -> None:
        target = self.exact if rule.match_type == "exact" else self.contains
        target.pop((rule.category_kind, rule.pattern), None)

    def exact_rules(self, kind: str) -> list[CategorizationRule]:
        return [r for (k, _), r in self.exact.items() if k == kind]

    def matching_contains(self, kind: str, key: str) -> list[CategorizationRule]:
        found = [r for (k, p), r in self.contains.items() if k == kind and p in key]
        return sorted(found, key=lambda r: len(r.pattern), reverse=True)

    def _usable(self, rule: CategorizationRule, minimum: float) -> bool:
        return rule.category_id not in self.inactive and float(rule.confidence) >= minimum

    def suggest(self, description: str, transaction_kind: str) -> Suggestion | None:
        kind = category_kind(transaction_kind)
        key = merchant_key(description)
        if kind is None or not key:
            return None

        rule = self.exact.get((kind, key))
        if rule is not None and self._usable(rule, MIN_EXACT_CONFIDENCE):
            return Suggestion(rule.category_id, "rule_exact", float(rule.confidence), rule)

        for rule in self.matching_contains(kind, key):
            if self._usable(rule, MIN_CONTAINS_CONFIDENCE):
                return Suggestion(rule.category_id, "rule_contains", float(rule.confidence), rule)

        best: tuple[float, CategorizationRule] | None = None
        for rule in self.exact_rules(kind):
            if not self._usable(rule, MIN_EXACT_CONFIDENCE):
                continue
            score = similarity(key, rule.pattern)
            if score >= MIN_SIMILARITY and (best is None or score > best[0]):
                best = (score, rule)
        if best is not None:
            score, rule = best
            return Suggestion(rule.category_id, "similarity", round(score * float(rule.confidence), 3), rule)
        return None
