import hmac
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Response, status

from app.core.config import get_settings
from app.core.deps import CurrentUser, CurrentWorkspace, DbSession
from app.core.ratelimit import limit_by_ip
from app.modules.ask import feedback, service
from app.modules.ask.schemas import AskOut, FeedbackIn, FeedbackOut
from app.shared.errors import NotFound

router = APIRouter(prefix="/ask", tags=["ask"])


@router.get("/examples", response_model=list[str], summary="Exemplos de perguntas")
async def examples() -> list[str]:
    return service.EXAMPLES


@router.get("", response_model=AskOut, summary="Pergunta em português sobre os lançamentos (respondida localmente)")
async def ask(q: Annotated[str, Query(min_length=1, max_length=300)], ctx: CurrentWorkspace,
              session: DbSession) -> AskOut:
    return await service.ask(session, ctx.workspace.id, q)


@router.post("/feedback", status_code=status.HTTP_204_NO_CONTENT,
             dependencies=[Depends(limit_by_ip("ask-feedback"))],
             summary="Enviar uma pergunta não entendida (sem números e sem ligação com quem enviou)")
async def send_feedback(payload: FeedbackIn, user: CurrentUser, session: DbSession) -> Response:
    # O login só evita abuso: quem enviou não é guardado.
    await feedback.record(session, payload.kind, payload.question, payload.interpretation, payload.comment)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _admin(x_cron_secret: str) -> None:
    secret = get_settings().cron_secret
    if not secret or not hmac.compare_digest(x_cron_secret, secret):
        raise NotFound("Não encontrado.")


@router.get("/internal/feedback", response_model=list[FeedbackOut], include_in_schema=False)
async def list_feedback(session: DbSession, x_cron_secret: str = Header(default="")) -> list[FeedbackOut]:
    """Para quem mantém o Porquinho (segredo CRON_SECRET). Ver docs/perguntar.md."""
    _admin(x_cron_secret)
    return [FeedbackOut.model_validate(f, from_attributes=True) for f in await feedback.recent(session)]


@router.delete("/internal/feedback/{feedback_id}", status_code=status.HTTP_204_NO_CONTENT, include_in_schema=False)
async def delete_feedback(feedback_id: uuid.UUID, session: DbSession, x_cron_secret: str = Header(default="")) -> Response:
    _admin(x_cron_secret)
    item = await session.get(feedback.AskFeedback, feedback_id)
    if item is not None:
        await session.delete(item)
        await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
