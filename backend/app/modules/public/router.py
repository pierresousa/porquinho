from fastapi import APIRouter, Response
from pydantic import BaseModel

from app.core.deps import DbSession
from app.modules.public import service

router = APIRouter(prefix="/public", tags=["public"])


class PublicStats(BaseModel):
    active_users: int  # pessoas que usaram de verdade nos últimos 30 dias
    days: int = service.ACTIVE_DAYS


@router.get("/stats", response_model=PublicStats, summary="Números públicos da página inicial (sem login)")
async def stats(session: DbSession, response: Response) -> PublicStats:
    response.headers["Cache-Control"] = "public, max-age=3600"
    return PublicStats(active_users=await service.active_users(session))
