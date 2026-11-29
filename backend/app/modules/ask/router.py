from typing import Annotated

from fastapi import APIRouter, Query

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.ask import service
from app.modules.ask.schemas import AskOut

router = APIRouter(prefix="/ask", tags=["ask"])


@router.get("/examples", response_model=list[str], summary="Exemplos de perguntas")
async def examples() -> list[str]:
    return service.EXAMPLES


@router.get("", response_model=AskOut, summary="Pergunta em português sobre os lançamentos (respondida localmente)")
async def ask(q: Annotated[str, Query(min_length=1, max_length=300)], ctx: CurrentWorkspace,
              session: DbSession) -> AskOut:
    return await service.ask(session, ctx.workspace.id, q)
