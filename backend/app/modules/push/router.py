from fastapi import APIRouter, Request, Response, status
from pydantic import BaseModel, Field

from app.core.deps import CurrentUser, DbSession
from app.modules.push import service

router = APIRouter(prefix="/push", tags=["push"])


class SubscriptionIn(BaseModel):
    endpoint: str = Field(min_length=10, max_length=2000)
    p256dh: str = Field(min_length=10, max_length=200)
    auth: str = Field(min_length=8, max_length=100)


class EndpointIn(BaseModel):
    endpoint: str = Field(min_length=10, max_length=2000)


@router.get("/key", summary="Chave pública para o navegador se inscrever")
async def key(session: DbSession) -> dict:
    value = await service.public_key(session)
    await session.commit()
    return {"public_key": value}


@router.post("/subscribe", status_code=status.HTTP_204_NO_CONTENT)
async def subscribe(payload: SubscriptionIn, request: Request, user: CurrentUser, session: DbSession) -> Response:
    if not payload.endpoint.startswith("https://"):
        return Response(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY)
    await service.subscribe(session, user.id, payload.endpoint, payload.p256dh, payload.auth,
                            request.headers.get("user-agent"))
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/unsubscribe", status_code=status.HTTP_204_NO_CONTENT)
async def unsubscribe(payload: EndpointIn, user: CurrentUser, session: DbSession) -> Response:
    await service.unsubscribe(session, user.id, payload.endpoint)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/test", summary="Manda uma notificação de teste para os seus aparelhos")
async def test(user: CurrentUser, session: DbSession) -> dict:
    sent = await service.notify(session, user.id, "Porquinho", "As notificações estão funcionando. 🐷",
                                "/configuracoes", "teste")
    await session.commit()
    return {"sent": sent}
