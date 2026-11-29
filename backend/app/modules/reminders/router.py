import hmac

from fastapi import APIRouter, Header
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.deps import CurrentWorkspace, DbSession
from app.modules.reminders import service
from app.shared.errors import NotFound

router = APIRouter(tags=["reminders"])


class ReminderOut(BaseModel):
    key: str
    account_name: str
    kind: str
    text: str


@router.get("/reminders", response_model=list[ReminderOut], summary="Extratos que já devem estar disponíveis")
async def reminders(ctx: CurrentWorkspace, session: DbSession) -> list[ReminderOut]:
    return [ReminderOut(key=r.key, account_name=r.account_name, kind=r.kind, text=r.text)
            for r in await service.pending(session, ctx.workspace.id)]


@router.post("/internal/reminders/run", include_in_schema=False)
async def run(session: DbSession, x_cron_secret: str = Header(default="")) -> dict:
    """Chamado uma vez por dia por um agendamento (GitHub Actions) com o segredo CRON_SECRET."""
    secret = get_settings().cron_secret
    if not secret or not hmac.compare_digest(x_cron_secret, secret):
        raise NotFound("Não encontrado.")
    return {"sent": await service.send_emails(session), "pushed": await service.push_daily(session)}
