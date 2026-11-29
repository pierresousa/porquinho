"""Entende perguntas em português sobre os lançamentos, sem IA: tudo local, nada sai do Porquinho.

Reconhece:
- o que medir: total gasto, total recebido, sobra, quantas vezes, média por mês, mês em que mais/menos
  gastou, maior compra e onde mais gastou (categorias ou lojas);
- o período: "em 2026", "este ano", "ano passado", "este mês", "mês passado", "em março",
  "de janeiro a março de 2026", "nos últimos 3 meses", "últimos 30 dias", "semana passada", "hoje", "ontem";
- o assunto: uma categoria (pelo nome ou por sinônimos, ex.: "carro" → Transporte), uma etiqueta
  ("#Viagem Praia") ou um trecho da descrição ("iFood", "Uber", "Netflix").
"""

import calendar
import datetime as dt
import re
import unicodedata
from dataclasses import dataclass, field

MONTHS = {
    "janeiro": 1, "fevereiro": 2, "marco": 3, "abril": 4, "maio": 5, "junho": 6, "julho": 7, "agosto": 8,
    "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12,
    "jan": 1, "fev": 2, "mar": 3, "abr": 4, "jun": 6, "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12,
}
_MONTH_RE = "|".join(sorted(MONTHS, key=len, reverse=True))
NUMBERS = {"um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6, "sete": 7,
           "oito": 8, "nove": 9, "dez": 10, "onze": 11, "doze": 12}

# Palavras do assunto que apontam para uma categoria padrão (pelo nome normalizado).
SYNONYMS = {
    "carro": "transporte", "combustivel": "transporte", "gasolina": "transporte", "etanol": "transporte",
    "posto": "transporte", "estacionamento": "transporte", "pedagio": "transporte", "onibus": "transporte",
    "metro": "transporte", "moto": "transporte",
    "comida": "restaurantes e delivery", "restaurante": "restaurantes e delivery", "delivery": "restaurantes e delivery",
    "lanche": "restaurantes e delivery", "almoco": "restaurantes e delivery", "jantar": "restaurantes e delivery",
    "supermercado": "mercado", "feira": "mercado",
    "aluguel": "moradia", "condominio": "moradia", "casa": "moradia",
    "luz": "contas da casa", "energia": "contas da casa", "agua": "contas da casa", "internet": "contas da casa",
    "gas": "contas da casa", "celular": "contas da casa",
    "farmacia": "saude", "remedio": "saude", "remedios": "saude", "medico": "saude", "plano de saude": "saude",
    "dentista": "saude", "academia": "saude",
    "escola": "educacao", "faculdade": "educacao", "curso": "educacao", "livros": "educacao",
    "cinema": "lazer", "show": "lazer", "bar": "lazer", "streaming": "assinaturas",
    "roupa": "vestuario", "roupas": "vestuario", "sapato": "vestuario", "tenis": "vestuario",
    "viagens": "viagem", "hotel": "viagem", "passagem": "viagem", "passagens": "viagem",
    "pet": "pets", "cachorro": "pets", "gato": "pets", "veterinario": "pets",
    "salao": "cuidados pessoais", "cabelo": "cuidados pessoais", "barbeiro": "cuidados pessoais",
    "presente": "presentes e doacoes", "presentes": "presentes e doacoes", "doacao": "presentes e doacoes",
    "imposto": "impostos e taxas", "impostos": "impostos e taxas", "ipva": "impostos e taxas",
    "iptu": "impostos e taxas", "taxas": "impostos e taxas", "tarifa": "impostos e taxas",
    "hora extra": "hora extra", "horas extras": "hora extra", "salarios": "salario", "plr": "plr",
    "rendimento": "rendimentos", "investimentos": "rendimentos",
}

STOPWORDS = set("""
quanto quanta quantos quantas qual quais que quando onde como eu meu minha meus minhas nos nosso nossa voce
gastei gastamos gasto gastos gastou gastaram gastar despesa despesas paguei pagamos pago pagar pagamentos pagamento
ganhei ganhamos ganho ganhos recebi recebemos receita receitas renda entrou entraram
com de do da dos das no na nos nas em o a os as um uma ao aos por para pra pro total valor valores foi foram
mais menos maior menor mes meses ano anos dia dias semana vez vezes tive tivemos teve ate e ou entre durante
media medio mensal mensalmente sobrou sobra sobraram economizei economia saldo todo toda todos todas
compra compras conta contas categoria categorias loja lojas lugar lugares estabelecimento estabelecimentos
cara caro top principais maiores menores este esse neste nesse esta essa nesta nessa atual passado passada ultimo ultimos
ultima ultimas hoje ontem desde ja tudo sem lancamentos lancamento etiqueta tag pedido pedidos
pedi pedimos comprei compramos usei usamos fui fomos tomei assinei abasteci abastecemos tenho temos ter sao
""".split())

MONTH_LABEL = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro",
               "outubro", "novembro", "dezembro"]


def normalize(text: str) -> str:
    s = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^\w#$ ]", " ", s)).strip()


@dataclass
class Period:
    start: dt.date
    end: dt.date
    label: str
    default: bool = False  # a pessoa não disse o período


@dataclass
class Query:
    intent: str  # total | count | average | month_max | month_min | largest | top | net
    direction: str  # expense | income
    period: Period
    subject: str | None = None  # texto do assunto como a pessoa escreveu (normalizado)
    tag: str | None = None
    by_merchant: bool = False  # "top" por loja em vez de categoria
    recognized: bool = True  # parece uma pergunta sobre os lançamentos
    notes: list[str] = field(default_factory=list)


def _month_end(year: int, month: int) -> dt.date:
    return dt.date(year, month, calendar.monthrange(year, month)[1])


def _add_months(day: dt.date, n: int) -> dt.date:
    m = day.month - 1 + n
    return dt.date(day.year + m // 12, m % 12 + 1, 1)


def _number(tok: str) -> int | None:
    return int(tok) if tok.isdigit() else NUMBERS.get(tok)


def parse_period(q: str, today: dt.date) -> tuple[Period | None, str]:
    """(período, texto sem a parte do período)."""
    year = today.year

    def cut(m: re.Match) -> str:
        return (q[: m.start()] + " " + q[m.end():]).strip()

    # de janeiro a março (de 2026)
    m = re.search(rf"\b(?:de|entre) ({_MONTH_RE})(?: de (\d{{4}}))? (?:a|ate|e) ({_MONTH_RE})(?: de (\d{{4}}))?\b", q)
    if m:
        y2 = int(m[4]) if m[4] else year
        y1 = int(m[2]) if m[2] else y2
        a, b = MONTHS[m[1]], MONTHS[m[3]]
        start, end = dt.date(y1, a, 1), _month_end(y2, b)
        return Period(start, end, f"{MONTH_LABEL[a - 1]} a {MONTH_LABEL[b - 1]} de {y2}"), cut(m)
    m = re.search(r"\b(?:nos |nas )?ultim[oa]s (\d+|\w+) (meses|mes|dias|dia|semanas|semana|anos|ano)\b", q)
    if m and _number(m[1]):
        n, unit = _number(m[1]), m[2]
        if unit.startswith("mes"):
            start = _add_months(today.replace(day=1), -(n - 1))
        elif unit.startswith("dia"):
            start = today - dt.timedelta(days=n - 1)
        elif unit.startswith("semana"):
            start = today - dt.timedelta(days=7 * n - 1)
        else:
            start = dt.date(year - n + 1, 1, 1)
        return Period(start, today, f"últimos {n} {unit}"), cut(m)
    m = re.search(r"\b(?:no |neste |nesse |este |esse |desse |deste )?(?:ultimo )?mes (?:passado|anterior)\b|\bultimo mes\b", q)
    if m:
        start = _add_months(today.replace(day=1), -1)
        return Period(start, _month_end(start.year, start.month), "mês passado"), cut(m)
    m = re.search(r"\b(?:neste|nesse|este|esse|desse|deste|no) mes(?: atual)?\b|\bmes atual\b", q)
    if m:
        return Period(today.replace(day=1), today, "este mês"), cut(m)
    m = re.search(r"\b(?:no )?ano passado\b|\bano anterior\b", q)
    if m:
        return Period(dt.date(year - 1, 1, 1), dt.date(year - 1, 12, 31), f"{year - 1}"), cut(m)
    m = re.search(r"\b(?:neste|nesse|este|esse|desse|deste) ano\b|\bano atual\b", q)
    if m:
        return Period(dt.date(year, 1, 1), today, f"{year}"), cut(m)
    m = re.search(r"\bsemana passada\b", q)
    if m:
        monday = today - dt.timedelta(days=today.weekday() + 7)
        return Period(monday, monday + dt.timedelta(days=6), "semana passada"), cut(m)
    m = re.search(r"\b(?:nesta|nessa|esta|essa) semana\b", q)
    if m:
        return Period(today - dt.timedelta(days=today.weekday()), today, "esta semana"), cut(m)
    m = re.search(r"\bhoje\b", q)
    if m:
        return Period(today, today, "hoje"), cut(m)
    m = re.search(r"\bontem\b", q)
    if m:
        d = today - dt.timedelta(days=1)
        return Period(d, d, "ontem"), cut(m)
    # em março (de 2026)
    m = re.search(rf"\b(?:em |de |no mes de )?({_MONTH_RE})(?: de| do)? ?(\d{{4}})?\b", q)
    if m and (m[1] not in ("mar", "set", "out") or m[2]):  # "mar", "set", "out" são palavras comuns
        month = MONTHS[m[1]]
        y = int(m[2]) if m[2] else (year if month <= today.month else year - 1)
        return Period(dt.date(y, month, 1), _month_end(y, month), f"{MONTH_LABEL[month - 1]} de {y}"), cut(m)
    m = re.search(r"\b(?:em|no ano de|de|no) (20\d\d)\b|\b(20\d\d)\b", q)
    if m:
        y = int(m[1] or m[2])
        return Period(dt.date(y, 1, 1), min(dt.date(y, 12, 31), today) if y == year else dt.date(y, 12, 31), f"{y}"), cut(m)
    return None, q


def parse(question: str, today: dt.date | None = None) -> Query:
    today = today or dt.date.today()
    q = normalize(question)
    tag = None
    m = re.search(r"#([\w]+(?: [\w]+)*)", q)
    if m:
        tag = m[1]
        q = (q[: m.start()] + q[m.end():]).strip()
    else:
        m = re.search(r"\b(?:etiqueta|tag) ([\w ]+)$", q)
        if m:
            tag = m[1].strip()
            q = q[: m.start()].strip()

    period, rest = parse_period(q, today)

    income_words = re.search(r"\b(ganhei|ganhamos|recebi|recebemos|receita|receitas|renda|ganhos|entrou|entraram)\b", rest)
    direction = "income" if income_words else "expense"

    if re.search(r"\b(quantas vezes|quantas compras|quantos pedidos|quantos lancamentos|quantas)\b", rest):
        intent = "count"
    elif re.search(r"\b(qual|que|em que) mes\b", rest) or re.search(r"\bmes (em )?que (eu )?mais\b", rest):
        intent = "month_min" if re.search(r"\bmenos\b", rest) else "month_max"
    elif re.search(r"\b(maior|mais cara|mais caro) (compra|gasto|despesa|conta)\b|\b(compra|gasto) mais (cara|caro)\b", rest):
        intent = "largest"
    elif re.search(r"\b(onde|com o que|com que|no que)( eu)? mais\b|\b(maiores|principais) (gastos|despesas)\b"
                   r"|\b(categorias?|lojas?|lugares) (que |onde |em que )?(eu )?mais\b|\btop\b", rest):
        intent = "top"
    elif re.search(r"\b(sobrou|sobra|sobraram|economizei|economizamos|saldo)\b", rest):
        intent = "net"
    elif re.search(r"\b(media|medio|por mes|mensal|mensalmente)\b", rest):
        intent = "average"
    else:
        intent = "total"
    by_merchant = bool(re.search(r"\b(loja|lojas|lugar|lugares|estabelecimento|estabelecimentos)\b", rest))

    if period is None:
        if intent in ("month_max", "month_min", "average"):
            period = Period(_add_months(today.replace(day=1), -11), today, "últimos 12 meses", default=True)
        else:
            period = Period(dt.date(today.year, 1, 1), today, f"{today.year}", default=True)

    words = [w for w in rest.split() if w not in STOPWORDS and not w.isdigit() and len(w) > 1]
    subject = " ".join(words) or None
    recognized = bool(re.search(
        r"\b(quanto|quanta|quantos|quantas|qual|quais|onde|media|gast\w*|ganh\w*|receb\w*|sobr\w*|maior|"
        r"economiz\w*|despesas?|paguei|compras?)\b", rest)) or tag is not None
    return Query(intent=intent, direction=direction, period=period, subject=subject, tag=tag, by_merchant=by_merchant,
                 recognized=recognized)
