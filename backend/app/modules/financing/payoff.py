"""Estratégias para quitar o financiamento mais cedo.

Cenários comparados a partir de hoje (todos com o mesmo dinheiro "a mais" por mês):

1. Sem nada a mais (como está).
2. Amortizar todo mês: o valor extra abate o saldo (reduzindo o prazo) a cada prestação.
3. Juntar na Selic e quitar de uma vez: o extra rende a Selic líquida de IR; quando o
   guardado cobre o saldo devedor, quita. O que sobrar no investimento é descontado do custo.
4. FGTS: depósitos de 8% do salário bruto (13 salários + 1/3 de férias por ano) rendendo
   ~3% a.a.; a cada 24 meses o saldo amortiza o financiamento (regra do SFH). Com e sem o
   extra mensal.

Custo de cada cenário = tudo o que sai do bolso a partir de hoje (prestações, amortizações,
quitação) − o que sobra investido no fim. FGTS conta como dinheiro seu.
"""

import datetime as dt
import logging
import time
from dataclasses import dataclass
from decimal import Decimal

from app.modules.crypto.http import new_client
from app.modules.financing import engine
from app.modules.financing.engine import Extra, State

logger = logging.getLogger("porquinho.financing")
ZERO = Decimal("0")
CENT = Decimal("0.01")
FGTS_RATE = Decimal("3")  # % a.a. (3% + TR; TR perto de zero)
FGTS_FACTOR = Decimal("0.08") * (Decimal(12) + 1 + Decimal(1) / 3) / 12  # 8% sobre 13,33 salários por ano
FGTS_EVERY = 24
SELIC_FALLBACK = Decimal("15")
_selic_cache: tuple[float, Decimal] | None = None


def q(v: Decimal) -> Decimal:
    return v.quantize(CENT)


def monthly(annual_pct: Decimal) -> Decimal:
    return Decimal(str((1 + float(annual_pct) / 100) ** (1 / 12) - 1))


async def current_selic() -> tuple[Decimal, str]:
    """Meta Selic (% a.a.) do Banco Central, série 432. Guarda por 12 h."""
    global _selic_cache
    if _selic_cache and time.monotonic() - _selic_cache[0] < 12 * 3600:
        return _selic_cache[1], "bcb"
    try:
        async with new_client() as client:
            resp = await client.get("https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados/ultimos/1",
                                    params={"formato": "json"})
            resp.raise_for_status()
            value = Decimal(str(resp.json()[-1]["valor"]).replace(",", "."))
        _selic_cache = (time.monotonic(), value)
        return value, "bcb"
    except Exception as exc:  # noqa: BLE001
        logger.warning("Selic indisponível: %s", type(exc).__name__)
        return SELIC_FALLBACK, "fallback"


@dataclass
class Scenario:
    key: str
    title: str
    end: dt.date | None
    months: int
    charges: Decimal  # juros + correção + seguros/taxas pagos daqui em diante
    earnings: Decimal  # rendimento do dinheiro guardado (Selic ou FGTS) até a quitação
    net_cost: Decimal  # charges − earnings: o que de fato custa
    note: str = ""


def _params(f) -> dict:
    return dict(system=f.system, annual_rate=f.annual_rate, index_monthly_pct=f.index_monthly_pct,
                monthly_fees=f.monthly_fees)


def _charges(rows) -> Decimal:
    return sum((r.interest + r.correction + r.fees for r in rows if r.kind == "installment"), ZERO)


def simulate(f, state: State, *, extra: Decimal = ZERO, fgts: tuple[Decimal, Decimal] | None = None,
             invest_rate_annual: Decimal | None = None, budget: list[Decimal] | None = None,
             ) -> tuple[dt.date | None, int, Decimal, Decimal]:
    """Mês a mês: paga a prestação, depois usa o dinheiro conforme a estratégia.

    Orçamento do mês = a prestação que você pagaria sem mudar nada (``budget``) + ``extra``: quando a
    prestação cai por causa de amortizações, a diferença continua indo para o financiamento (ou para o
    investimento), para comparar estratégias com o mesmo dinheiro saindo do bolso.

    - sem ``invest_rate_annual``: amortiza a sobra do orçamento todo mês;
    - com ``invest_rate_annual``: guarda a sobra rendendo e quita quando cobrir o saldo;
    - ``fgts`` = (saldo, depósito mensal): rende 3% a.a. e amortiza na 1ª prestação e a cada 24 meses.
    Devolve (fim, meses, encargos, rendimentos).
    """
    params = _params(f)
    budget = budget or []
    current = state
    charges = earnings = ZERO
    pot = ZERO
    pot_rate = monthly(invest_rate_annual) if invest_rate_annual is not None else ZERO
    fgts_balance, fgts_deposit = fgts or (ZERO, ZERO)
    fgts_rate = monthly(FGTS_RATE)
    months, end = 0, None
    while current.balance > CENT and current.remaining > 0 and months < 720:
        rows, current = engine.run(current, until=current.next_due, **params)
        inst = [r for r in rows if r.kind == "installment"]
        if not inst:
            break
        charges += _charges(inst)
        months += 1
        end = inst[-1].due_date
        if current.balance <= CENT:
            break
        paid_now = sum((r.total for r in inst), ZERO)
        spare = extra
        if budget:
            spare += max(ZERO, (budget[months - 1] if months <= len(budget) else ZERO) - paid_now)
        amount = ZERO
        if fgts:
            gain = fgts_balance * fgts_rate
            earnings += gain
            fgts_balance += gain
            if months == 1 or months % FGTS_EVERY == 1:
                amount += fgts_balance
                fgts_balance = ZERO
            fgts_balance += fgts_deposit
        if invest_rate_annual is None:
            amount += spare
        amount = min(amount, current.balance)
        if amount > CENT:
            _, current = engine.run(current, extras=[Extra(end, amount, "term")], until=end, **params)
        if invest_rate_annual is not None:
            # FGTS (se houver) já abateu o saldo; a sobra do mês vai para o investimento.
            gain = pot * pot_rate
            earnings += gain
            pot += gain + spare
            if pot >= current.balance:
                pot -= current.balance
                current = State(ZERO, 0, current.next_due, current.next_number)
                break
    return end, months, q(charges), q(earnings)


def _scenario(key, title, note, result) -> Scenario:
    end, months, charges, earnings = result
    return Scenario(key, title, end, months, charges, earnings, q(charges - earnings), note)


def _brl(v: Decimal) -> str:
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def compare(f, state: State, extra: Decimal, selic: Decimal, ir_pct: Decimal,
            fgts: tuple[Decimal, Decimal] | None) -> list[Scenario]:
    base_rows, _ = engine.run(state, **_params(f))
    budget = [r.total for r in base_rows if r.kind == "installment"]
    out = [_scenario("base", "Como está", "Pagando só as prestações.", simulate(f, state))]
    net = selic * (1 - ir_pct / 100)
    if extra > 0:
        out.append(_scenario("amortize", "Amortizar todo mês",
                             f"{_brl(extra)} a mais por mês, mantendo o valor que você paga hoje: a sobra abate o saldo.",
                             simulate(f, state, extra=extra, budget=budget)))
        out.append(_scenario("invest", "Juntar na Selic e quitar de uma vez",
                             f"{_brl(extra)} por mês rendendo {str(round(net, 2)).replace('.', ',')}% a.a. "
                             "(Selic menos IR); quita quando o guardado cobre o saldo.",
                             simulate(f, state, extra=extra, invest_rate_annual=net, budget=budget)))
    if fgts and (fgts[0] > 0 or fgts[1] > 0):
        out.append(_scenario("fgts", "Usar o FGTS a cada 2 anos",
                             f"Saldo de {_brl(fgts[0])} agora e depósitos de {_brl(fgts[1])}/mês, "
                             "amortizando a cada 24 meses (mantendo o valor que você paga hoje).", simulate(f, state, fgts=fgts, budget=budget)))
        if extra > 0:
            out.append(_scenario("fgts_amortize", "FGTS + amortizar todo mês", "As duas estratégias juntas.",
                                 simulate(f, state, extra=extra, fgts=fgts, budget=budget)))
            out.append(_scenario("fgts_invest", "FGTS + juntar na Selic e quitar",
                                 "O FGTS amortiza a cada 2 anos e o extra fica rendendo até dar para quitar.",
                                 simulate(f, state, extra=extra, fgts=fgts, invest_rate_annual=net, budget=budget)))
    return out


def verdict(f, selic: Decimal, ir_pct: Decimal) -> str:
    """Compara o custo do financiamento com o rendimento líquido da Selic."""
    fin = ((1 + float(engine.monthly_rate(f.annual_rate)) + float(f.index_monthly_pct) / 100) ** 12 - 1) * 100
    net = float(selic * (1 - ir_pct / 100))
    fmt = lambda v: f"{v:.1f}".replace(".", ",")  # noqa: E731
    if fin > net:
        return (f"Amortizar costuma ganhar: o financiamento custa cerca de {fmt(fin)}% a.a. e a Selic rende "
                f"{fmt(net)}% a.a. depois do IR. Cada real amortizado economiza a taxa do financiamento, sem risco.")
    return (f"Juntar pode compensar: a Selic líquida ({fmt(net)}% a.a.) está acima do custo do financiamento "
            f"(cerca de {fmt(fin)}% a.a.). Além disso, o dinheiro guardado continua disponível para emergências.")
