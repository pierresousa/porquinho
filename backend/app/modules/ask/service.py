"""Responde as perguntas com os lançamentos do espaço (sem IA, nada sai do Porquinho)."""

import datetime as dt
import uuid
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.accounts.models import FinancialAccount
from app.modules.accounts.visibility import account_filter, in_scope
from app.modules.ask.parser import MONTH_LABEL, SYNONYMS, normalize, parse
from app.modules.ask.brands import find_brand
from app.modules.ask.topics import find_topic
from app.modules.ask.fuzzy import close_brand, raw_norm, similar, text_matches
from app.modules.ask.schemas import AskOut, AskRow
from app.modules.categories.models import Category
from app.modules.categorization.normalizer import merchant_key
from app.modules.transactions.models import Transaction

ZERO = Decimal("0")
CENT = Decimal("0.01")
EXAMPLES = [
    "Quanto gastei com iFood em 2026?",
    "Qual mês mais gastei com carro?",
    "Onde mais gastei no mês passado?",
    "Quantas corridas na 99 nos últimos 3 meses?",
    "Quanto gastei no 1º trimestre?",
    "Quanto ganhei de PLR este ano?",
    "Qual foi minha maior compra em 2026?",
    "Quanto sobrou em outubro?",
]


def brl(v: Decimal) -> str:
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _month_label(key: str) -> str:
    y, m = key.split("-")
    return f"{MONTH_LABEL[int(m) - 1]} de {y}"


def period_phrase(label: str) -> str:
    fixed = {"mês passado": "no mês passado", "este mês": "neste mês", "semana passada": "na semana passada",
             "esta semana": "nesta semana", "hoje": "hoje", "ontem": "ontem"}
    if label in fixed:
        return fixed[label]
    if label.startswith("últimos"):
        return f"nos {label}"
    return f"em {label}"


def _months_in(start: dt.date, end: dt.date) -> int:
    return (end.year - start.year) * 12 + end.month - start.month + 1


async def _categories(session: AsyncSession, ws: uuid.UUID) -> list[Category]:
    return list(await session.scalars(
        # Inclui categorias criadas no espaço de contas que aparecem aqui (ex.: conta do grupo no Pessoal).
        select(Category).where(or_(
            Category.workspace_id == ws, Category.workspace_id.is_(None),
            Category.workspace_id.in_(select(FinancialAccount.workspace_id).where(account_filter(ws))),
        ))
    ))


def match_categories(subject: str, categories: list[Category], direction: str) -> list[Category]:
    """Categoria pelo nome ("mercado", "restaurantes"), por uma palavra dele ("delivery") ou sinônimo ("carro")."""
    target = SYNONYMS.get(subject, subject)
    kind_first = sorted(categories, key=lambda c: c.kind != direction)
    names = [(c, normalize(c.name)) for c in kind_first]
    for test in (
        lambda n: n == target,
        lambda n: n.startswith(target) or target.startswith(n),
        lambda n: target in n.split(),
        lambda n: len(target) >= 4 and any(w.startswith(target) or target.startswith(w) for w in n.split() if len(w) >= 4),
        lambda n: len(target) >= 5 and any(similar(target, w) >= 0.85 for w in n.split() if len(w) >= 5),
    ):
        found = [c for c, n in names if test(n)]
        if found:
            kind = found[0].kind
            return [c for c in found if c.kind == kind]
    return []


async def ask(session: AsyncSession, ws: uuid.UUID, question: str, today: dt.date | None = None) -> AskOut:
    today = today or dt.date.today()
    q = parse(question, today)
    if not q.recognized:
        return AskOut(understood=False, answer="Não entendi a pergunta. Tente perguntar sobre gastos ou ganhos, por exemplo:",
                      suggestions=EXAMPLES)

    categories = await _categories(session, ws)
    by_id = {c.id: c for c in categories}
    chips: list[str] = []
    category_ids: set[uuid.UUID] | None = None
    text_filter: str | None = None
    brand_filter = None
    topic = None
    topic_categories: set[uuid.UUID] = set()
    subject_label = None

    tag = None
    if q.tag:
        tags = await session.scalars(
            select(Transaction.tags).where(in_scope(ws), Transaction.deleted_at.is_(None))
        )
        known = {t for row in tags for t in (row or [])}
        tag = next((t for t in known if normalize(t) == q.tag), None)
        if tag is None:
            return AskOut(understood=True, answer=f"Não encontrei a etiqueta #{q.tag}.",
                          interpretation=[f"Etiqueta #{q.tag}"], suggestions=[f"#{t}" for t in sorted(known)][:8])
        subject_label = f"#{tag}"
        chips.append(f"Etiqueta {subject_label}")
    elif q.subject and find_topic(q.subject) and not find_brand(q.subject):
        topic = find_topic(q.subject)
        subject_label = topic.name
        chips.append(f"{topic.name}: {topic.includes}")
        # Uma categoria da pessoa com esse nome (ex.: "Despesas com carro") também entra, inteira.
        topic_categories = {c.id for c in match_categories(q.subject, categories, "expense") if c.kind == "expense"}
        if topic_categories:
            chips.append("Categoria " + " / ".join(by_id[c].name for c in topic_categories))
    elif q.subject:
        exact_brand = find_brand(q.subject)
        found = [] if exact_brand else match_categories(q.subject, categories, q.direction)
        if found:
            category_ids = {c.id for c in found}
            subject_label = " / ".join(c.name for c in found)
            chips.append(f"Categoria {subject_label}")
            if found[0].kind == "income":
                q.direction = "income" if q.intent != "net" else q.direction
        else:
            brand = close_brand(q.subject)
            if brand:
                brand_filter = brand
                subject_label = brand.name
                chips.append(f"Empresa {brand.name}")
            else:
                text_filter = q.subject
                subject_label = f"“{q.subject}”"
                chips.append(f"Descrição parecida com {subject_label}")

    p = q.period
    rows = list(await session.scalars(
        select(Transaction).where(
            in_scope(ws), Transaction.deleted_at.is_(None),
            Transaction.date >= p.start, Transaction.date <= p.end,
            Transaction.kind.in_(("expense", "refund", "income", "fund")),
        )
    ))

    def keep(t: Transaction) -> bool:
        if tag and tag not in (t.tags or []):
            return False
        if category_ids is not None and t.category_id not in category_ids:
            return False
        if brand_filter is not None and not brand_filter.matches(raw_norm(t.description)):
            return False
        if topic is not None and (t.kind == "income" or (
                t.category_id not in topic_categories and not topic.matches(raw_norm(t.description)))):
            return False
        return not (text_filter and not text_matches(text_filter, t.description))

    rows = [t for t in rows if keep(t)]
    # Guardar na caixinha não é gasto; o que ela pagou é.
    spend = [t for t in rows if t.kind == "fund" or (t.kind in ("expense", "refund") and not t.envelope_id)]
    income = [t for t in rows if t.kind == "income"]
    chosen = income if q.direction == "income" else spend

    def value(t: Transaction) -> Decimal:
        return t.amount if t.kind == "income" else -t.amount

    total = sum((value(t) for t in chosen), ZERO).quantize(CENT)
    what = "recebeu" if q.direction == "income" else "gastou"
    of = f" com {subject_label}" if subject_label and q.direction == "expense" else (f" de {subject_label}" if subject_label else "")
    period_text = period_phrase(p.label)
    chips.insert(0, {"total": "Total", "count": "Quantas vezes", "average": "Média por mês", "month_max": "Mês com mais",
                     "month_min": "Mês com menos", "largest": "Maior lançamento", "top": "Onde mais",
                     "net": "Sobra"}[q.intent] + (" recebido" if q.direction == "income" and q.intent == "total" else ""))
    chips.append(p.label.capitalize() + (" (padrão)" if p.default else ""))
    details: list[AskRow] = []

    if q.intent == "net":
        got = sum((value(t) for t in income), ZERO)
        spent = sum((value(t) for t in spend), ZERO)
        net = (got - spent).quantize(CENT)
        answer = (f"{'Sobraram' if net >= 0 else 'Faltaram'} {brl(abs(net))} {period_text}: "
                  f"ganhos de {brl(got)} e gastos de {brl(spent)}.")
        details = [AskRow(label="Ganhos", value=got.quantize(CENT)), AskRow(label="Gastos", value=spent.quantize(CENT))]
    elif not chosen:
        answer = f"Não encontrei {'ganhos' if q.direction == 'income' else 'gastos'}{of} {period_text}."
    elif q.intent == "count":
        n = len([t for t in chosen if value(t) > 0])
        answer = f"{n} {'vez' if n == 1 else 'vezes'}{of} {period_text}, somando {brl(total)}."
    elif q.intent == "average":
        months = _months_in(p.start, p.end)
        avg = (total / months).quantize(CENT)
        answer = f"Em média você {what} {brl(avg)} por mês{of} ({p.label}, total de {brl(total)} em {months} meses)."
    elif q.intent in ("month_max", "month_min"):
        per: dict[str, Decimal] = defaultdict(lambda: ZERO)
        for t in chosen:
            per[t.date.strftime("%Y-%m")] += value(t)
        ordered = sorted(per.items(), key=lambda kv: kv[1], reverse=q.intent == "month_max")
        key, amount = ordered[0]
        word = "mais" if q.intent == "month_max" else "menos"
        answer = f"O mês em que você {word} {'recebeu' if q.direction == 'income' else 'gastou'}{of} foi {_month_label(key)}: {brl(amount)}."
        if q.intent == "month_min" and len(per) < _months_in(p.start, p.end):
            answer += " (Considerando só os meses que tiveram lançamentos.)"
        details = [AskRow(label=_month_label(k), value=v.quantize(CENT)) for k, v in sorted(per.items())]
    elif q.intent == "largest":
        top = sorted(chosen, key=value, reverse=True)[:5]
        t = top[0]
        answer = f"{'Seu maior ganho' if q.direction == 'income' else 'Sua maior compra'}{of} {period_text} foi “{t.description}” em {t.date:%d/%m/%Y}: {brl(value(t))}."
        details = [AskRow(label=x.description, value=value(x).quantize(CENT), hint=f"{x.date:%d/%m/%Y}") for x in top]
    elif q.intent == "top":
        groups: dict[str, Decimal] = defaultdict(lambda: ZERO)
        names: dict[str, str] = {}
        for t in chosen:
            if q.by_merchant or category_ids is not None:
                k = merchant_key(t.description) or t.description
                names.setdefault(k, t.description)
            else:
                c = by_id.get(t.category_id)
                k = c.name if c else "Sem categoria"
                names[k] = k
            groups[k] += value(t)
        ordered = sorted(groups.items(), key=lambda kv: kv[1], reverse=True)[:5]
        first = names[ordered[0][0]]
        answer = f"Onde você mais {what}{of} {period_text} foi {first}: {brl(ordered[0][1])} de {brl(total)}."
        details = [AskRow(label=names[k], value=v.quantize(CENT),
                          hint=f"{(v / total * 100):.0f}%" if total > 0 else None) for k, v in ordered]
    else:
        n = len(chosen)
        answer = f"Você {what} {brl(total)}{of} {period_text} ({n} {'lançamento' if n == 1 else 'lançamentos'})."
        if subject_label and n:
            per: dict[str, Decimal] = defaultdict(lambda: ZERO)
            for t in chosen:
                per[t.date.strftime("%Y-%m")] += value(t)
            if len(per) > 1:
                details = [AskRow(label=_month_label(k), value=v.quantize(CENT)) for k, v in sorted(per.items())]

    if p.default and q.intent not in ("net",):
        answer += f" Considerei {p.label}; para outro período, diga por exemplo “em 2025” ou “no mês passado”."
    return AskOut(understood=True, answer=answer, interpretation=chips, details=details)
