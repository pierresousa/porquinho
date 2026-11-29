from fastapi import APIRouter

from app.core.deps import CurrentWorkspace, DbSession
from app.modules.cards import service
from app.modules.cards.schemas import CardOut

router = APIRouter(prefix="/cards", tags=["cards"])


@router.get("", response_model=list[CardOut], summary="Cartões por fatura: valor, vencimento, pagamento e limite")
async def cards(ctx: CurrentWorkspace, session: DbSession) -> list[CardOut]:
    return await service.overview(session, ctx.workspace.id)
