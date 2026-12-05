"""Lembretes de importação: quando um extrato ou fatura novo já deve estar disponível.

- Cartão: a próxima fatura fecha cerca de um mês depois do fim do período da última
  importada. Dois dias depois do fechamento, sem importação nova, vira lembrete.
- Conta corrente: a partir do dia 3, se os lançamentos importados não chegam ao fim do mês
  anterior, vira lembrete.

Contas sem nenhuma importação (só lançamentos manuais) não geram lembrete.
"""

import calendar
import datetime as dt
import logging
import uuid
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.accounts.visibility import account_filter
from app.core import mailer
from app.core.config import get_settings
from app.modules.accounts.models import FinancialAccount
from app.modules.auth.models import User
from app.modules.imports.models import ImportBatch
from app.modules.reminders.models import NotificationLog
from app.modules.transactions.models import Transaction
from app.modules.workspaces.models import Workspace, WorkspaceMember

logger = logging.getLogger("porquinho.reminders")
CARD_GRACE = dt.timedelta(days=2)
MONTHS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
          "novembro", "dezembro"]


@dataclass
class Reminder:
    key: str
    account_id: uuid.UUID
    account_name: str
    kind: str  # card | checking
    since: dt.date
    text: str


def _plus_month(day: dt.date) -> dt.date:
    y, m = (day.year + 1, 1) if day.month == 12 else (day.year, day.month + 1)
    return dt.date(y, m, min(day.day, calendar.monthrange(y, m)[1]))


def _fmt(day: dt.date) -> str:
    return day.strftime("%d/%m")


async def pending(session: AsyncSession, workspace_id: uuid.UUID, today: dt.date | None = None) -> list[Reminder]:
    today = today or dt.date.today()
    accounts = await session.scalars(
        select(FinancialAccount).where(account_filter(workspace_id),
                                       FinancialAccount.archived_at.is_(None))
    )
    out = []
    for acc in accounts:
        last_period = await session.scalar(
            select(func.max(ImportBatch.period_end)).where(ImportBatch.account_id == acc.id,
                                                           ImportBatch.reverted_at.is_(None))
        )
        last_tx = await session.scalar(
            select(func.max(Transaction.date)).where(Transaction.account_id == acc.id,
                                                     Transaction.deleted_at.is_(None),
                                                     Transaction.import_batch_id.is_not(None))
        )
        if last_period is None and last_tx is None:
            continue
        if acc.type == "credit_card":
            closed = last_period or last_tx
            next_close = _plus_month(closed)
            if today >= next_close + CARD_GRACE:
                out.append(Reminder(
                    key=f"card:{acc.id}:{next_close:%Y-%m}", account_id=acc.id, account_name=acc.name, kind="card",
                    since=next_close,
                    text=f"A fatura do {acc.name} fechou por volta de {_fmt(next_close)}. Importe o PDF ou CSV.",
                ))
        elif acc.type == "checking":
            covered = max(d for d in (last_period, last_tx) if d)
            prev_end = today.replace(day=1) - dt.timedelta(days=1)
            if today.day >= 3 and covered < prev_end - dt.timedelta(days=2):
                month = MONTHS[prev_end.month - 1]
                out.append(Reminder(
                    key=f"checking:{acc.id}:{prev_end:%Y-%m}", account_id=acc.id, account_name=acc.name,
                    kind="checking", since=prev_end,
                    text=f"O extrato da {acc.name} vai até {_fmt(covered)}. Importe o de {month}.",
                ))
    out.sort(key=lambda r: r.since)
    return out


async def send_emails(session: AsyncSession, today: dt.date | None = None) -> int:
    """Um e-mail por pessoa com os lembretes novos de todos os espaços dela. Devolve quantos enviou."""
    per_user: dict[uuid.UUID, list[tuple[str, Reminder]]] = {}
    users: dict[uuid.UUID, User] = {}
    for workspace in await session.scalars(select(Workspace)):
        reminders = await pending(session, workspace.id, today)
        if not reminders:
            continue
        members = await session.scalars(
            select(User).join(WorkspaceMember, WorkspaceMember.user_id == User.id)
            .where(WorkspaceMember.workspace_id == workspace.id, User.notify_email.is_(True))
        )
        for user in members:
            users[user.id] = user
            mine = per_user.setdefault(user.id, [])
            seen = {r.key for _, r in mine}
            # A mesma conta pode aparecer no Pessoal e no grupo: um aviso só.
            mine.extend((workspace.name, r) for r in reminders if r.key not in seen)

    sent = 0
    app_url = get_settings().app_url
    for user_id, items in per_user.items():
        done = set(await session.scalars(
            select(NotificationLog.key).where(NotificationLog.user_id == user_id,
                                              NotificationLog.key.in_([r.key for _, r in items]))
        ))
        new = [(w, r) for w, r in items if r.key not in done]
        if not new:
            continue
        user = users[user_id]
        lines = [f"• {r.text}" for _, r in new]
        text = (
            f"Oi, {user.name.split(' ')[0]}!\n\nTem extrato novo esperando no Porquinho:\n\n" + "\n".join(lines)
            + f"\n\nImportar: {app_url}/importar\n\nPara não receber estes lembretes, desligue em Configurações."
        )
        items_html = "".join(f"<li>{r.text}</li>" for _, r in new)
        html = (
            f"<p>Oi, {user.name.split(' ')[0]}!</p><p>Tem extrato novo esperando no Porquinho:</p><ul>{items_html}</ul>"
            f'<p><a href="{app_url}/importar">Importar agora</a></p>'
            '<p style="color:#71717a;font-size:12px">Para não receber estes lembretes, desligue em Configurações.</p>'
        )
        if await mailer.send(user.email, user.name, "Hora de importar seus extratos", text, html):
            for _, r in new:
                session.add(NotificationLog(user_id=user_id, key=r.key))
            sent += 1
    await session.commit()
    logger.info("Lembretes enviados: %s", sent)
    return sent


async def push_daily(session: AsyncSession, today: dt.date | None = None) -> int:
    """Notificações no aparelho: extrato para importar e orçamento a partir de 80%. Sem repetir."""
    from app.modules.insights import service as insights
    from app.modules.push import service as push
    from app.modules.push.models import PushSubscription

    today = today or dt.date.today()
    with_devices = set(await session.scalars(select(PushSubscription.user_id).distinct()))
    if not with_devices:
        return 0
    sent = 0
    for workspace in await session.scalars(select(Workspace)):
        members = set(await session.scalars(
            select(WorkspaceMember.user_id).where(WorkspaceMember.workspace_id == workspace.id)
        )) & with_devices
        if not members:
            continue
        items: list[tuple[str, str, str, str]] = [
            (f"push:{r.key}", "Hora de importar", r.text, "/importar") for r in await pending(session, workspace.id, today)
        ]
        # Véspera de vencimento: contas fixas, faturas, prestações e DARF que vencem amanhã.
        from app.modules.calendar import service as due_calendar

        tomorrow = today + dt.timedelta(days=1)
        for e in await due_calendar.events(session, workspace.id, tomorrow, tomorrow, today):
            if e.status == "paid":
                continue
            amount = f"{e.amount:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
            items.append((f"push:due:{e.key}", "Vence amanhã", f"{e.title}: R$ {amount}"
                          + (" (estimado)" if e.estimated else "") + ".", e.url))
        # Caixinhas: a partir do dia 5, lembra o que ainda falta guardar no mês (uma vez por mês).
        if today.day >= 5:
            from app.modules.envelopes import service as envelopes

            for env in (await envelopes.overview(session, workspace.id, today)).envelopes:
                if env.missing_this_month > 0:
                    value = f"{env.missing_this_month:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
                    items.append((f"push:envelope:{env.id}:{today:%Y-%m}", "Caixinhas",
                                  f"Falta guardar R$ {value} na caixinha {env.name} este mês.",
                                  "/planejamento?aba=caixinhas"))
        # Open Finance: avisa 15 e 3 dias antes de vencer (Client Secret e autorização do banco) e ao vencer.
        from app.modules.openfinance.service import workspace_notices

        for n in await workspace_notices(session, workspace.id, today):
            items.append((f"push:{n.key}", "Open Finance", n.text, "/importar/open-finance"))
        month = today.replace(day=1)
        for b in (await insights.budgets(session, workspace.id, month, today)).budgets:
            if b.status == "ok":
                continue
            name = b.category.name if b.category else "Categoria"
            text = (f"{name}: passou do limite de R$ {b.amount} este mês." if b.status == "over"
                    else f"{name}: {int(b.pct * 100)}% do orçamento do mês já foi usado.")
            items.append((f"push:budget:{workspace.id}:{name}:{month:%Y-%m}:{b.status}", "Orçamento", text,
                          "/planejamento?aba=orcamentos"))
        for user_id in members:
            done = set(await session.scalars(
                select(NotificationLog.key).where(NotificationLog.user_id == user_id,
                                                  NotificationLog.key.in_([k for k, *_ in items]))
            ))
            for key, title, body, url in items:
                if key in done:
                    continue
                if await push.notify(session, user_id, title, body, url, tag=key[:60]):
                    sent += 1
                session.add(NotificationLog(user_id=user_id, key=key[:120]))
    await session.commit()
    return sent
