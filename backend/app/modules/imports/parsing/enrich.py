"""Ajustes pós-leitura, independentes do banco.

- Transferências para o próprio titular (Pix "para mim mesmo") viram ``transfer``,
  para não inflar ganhos/despesas quando o dinheiro só muda de conta.
- Sugestão inicial de categoria por palavras-chave. A Fase 4 acrescenta o
  aprendizado com as correções do usuário, que tem prioridade sobre isto.
"""

import re

from app.modules.imports.parsing.text import normalize
from app.modules.imports.parsing.types import ParsedStatement

# (regex sobre o texto normalizado, slug da categoria padrão)
EXPENSE_KEYWORDS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(p), slug)
    for p, slug in [
        (r"\b(uber|uberrides|99 ?pop|99\b|cabify|taxi|metro|sptrans|bilhete unico|estacionamento|sem parar|conectcar|veloe|pedagio)", "transporte"),
        (r"\b(auto ?posto|posto|ipiranga|shell|petrobras|br mania|combustivel)", "transporte"),
        (r"\b(ifood|ifd|rappi|restaurante|lanchonete|padaria|pizzaria|burger|mc ?donalds|burger king|outback|starbucks|cafe)\b", "restaurantes"),
        (r"\b(supermercado|mercado(?! ?livre| ?pago)|atacad|assai|carrefour|pao de acucar|hortifruti|sodexo|acougue|casa de carnes)\b", "mercado"),
        (r"\b(netflix|spotify|youtube|crunchyroll|disney|hbo|prime video|amazon prime|deezer|apple com|google one|globoplay|paramount|wellhub|gympass|chatgpt|openai|anthropic|claude)", "assinaturas"),
        (r"\b(drogaria|drogasil|droga raia|farmacia|pague menos|hospital|clinica|laboratorio|unimed|amil|odonto)", "saude"),
        (r"\b(comgas|edp|enel|cemig|copel|sabesp|vivo|claro|tim|oi fibra|net servicos|condominio|aluguel)\b", "contas-casa"),
        (r"\b(mercadolivre|mercado livre|amazon|shopee|aliexpress|magalu|magazine luiza|americanas|shein|casas bahia)\b", "compras"),
        (r"\b(decolar|latam|gol linhas|azul linhas|booking|airbnb|hotel|123milhas)\b", "viagem"),
        (r"\b(escola|faculdade|universidade|curso|udemy|alura|livraria)\b", "educacao"),
        (r"\b(cinema|ingresso|sympla|steam|playstation|xbox|nintendo)\b", "lazer"),
        (r"\b(petshop|pet shop|petz|cobasi|veterinari)", "pets"),
        (r"\b(iof|tarifa|anuidade|juros|multa|imposto|darf|ipva|iptu)\b", "impostos-taxas"),
    ]
]

INCOME_KEYWORDS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(salario|folha de pagamento|pagto salario|proventos)\b"), "salario"),
    (re.compile(r"\b(plr|participacao nos lucros)\b"), "plr"),
    (re.compile(r"\b(rendimento|rendimentos|juros sobre capital|dividendo)"), "rendimentos"),
    (re.compile(r"\b(uber do brasil|99 tecnologia|ifood repasse)\b"), "atividade-extra"),
]


def keyword_hint(description: str, kind: str) -> str | None:
    n = normalize(description)
    rules = INCOME_KEYWORDS if kind == "income" else EXPENSE_KEYWORDS
    for pattern, slug in rules:
        if pattern.search(n):
            return slug
    return None


def _owner_tokens(owner_name: str) -> set[str]:
    return {t for t in normalize(owner_name).split() if len(t) > 2}


def enrich(statement: ParsedStatement, owner_name: str | None) -> ParsedStatement:
    tokens = _owner_tokens(owner_name or "")
    for tx in statement.transactions:
        if (
            statement.statement_kind == "checking"
            and len(tokens) >= 2
            and tx.kind in {"income", "expense"}
            and tokens <= set(normalize(tx.description).split())
        ):
            tx.kind = "transfer"
            tx.category_hint = None
            continue
        if tx.kind in {"income", "expense", "refund"} and tx.category_hint is None:
            tx.category_hint = keyword_hint(tx.description, tx.kind)
        if tx.kind not in {"income", "expense", "refund"}:
            tx.category_hint = None
    return statement
