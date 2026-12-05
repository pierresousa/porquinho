from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import logging

from fastapi import APIRouter, Depends, FastAPI, Request
from pydantic import BaseModel, Field
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.deps import DbSession
from app.core.observability import RequestContextMiddleware, capture_message, configure_logging, init_sentry
from app.core.ratelimit import limit_by_ip
from app.modules.accounts.router import router as accounts_router
from app.modules.auth.router import router as auth_router
from app.modules.categories.router import router as categories_router
from app.modules.categories.seed import ensure_system_categories
from app.modules.categorization.router import router as categorization_router
from app.modules.crypto.router import router as crypto_router
from app.modules.dashboard.router import router as dashboard_router
from app.modules.export.router import router as export_router
from app.modules.financing.router import router as financing_router
from app.modules.financing.router import fgts_router
from app.modules.planning.router import router as planning_router
from app.modules.reports.router import router as reports_router
from app.modules.ask.router import router as ask_router
from app.modules.envelopes.router import router as envelopes_router
from app.modules.openfinance.router import router as openfinance_router
from app.modules.public.router import router as public_router
from app.modules.calendar.router import router as calendar_router
from app.modules.cards.router import router as cards_router
from app.modules.goals.router import router as goals_router
from app.modules.wealth.router import router as wealth_router
from app.modules.insights.router import router as insights_router
from app.modules.push.router import router as push_router
from app.modules.reminders.router import router as reminders_router
from app.modules.splits.router import invites_router as split_invites_router
from app.modules.splits.router import router as splits_router
from app.modules.stocks.router import router as stocks_router
from app.modules.imports.router import router as imports_router
from app.modules.investments.router import router as investments_router
from app.modules.salary.router import router as salary_router
from app.modules.transactions.router import router as transactions_router
from app.modules.workspaces.router import invites_router
from app.modules.workspaces.router import router as workspaces_router
from app.shared.errors import AppError

settings = get_settings()
configure_logging()
logger = logging.getLogger("porquinho")
init_sentry(settings.sentry_dsn, settings.environment)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # Sincroniza as categorias padrão a cada start (idempotente).
    async with SessionLocal() as session:
        await ensure_system_categories(session)
        await session.commit()
    yield


app = FastAPI(
    title="Porquinho API",
    version="1.0.0",
    description="Gestão financeira pessoal, familiar e de investimentos.",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
    lifespan=lifespan,
)

app.add_middleware(RequestContextMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AppError)
async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message}, headers=exc.headers)


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
    request_id = getattr(request.state, "request_id", "-")
    logger.exception("Erro inesperado rid=%s em %s %s", request_id, request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": f"Erro inesperado no servidor. Se continuar, informe o código {request_id}."},
        headers={"X-Request-ID": request_id},
    )


api = APIRouter(prefix="/api/v1")


@api.get("/health", tags=["infra"], summary="Healthcheck (usado pelo Render)")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@api.get("/health/db", tags=["infra"], summary="Verifica a conexão com o banco")
async def health_db(session: DbSession) -> dict[str, str]:
    from sqlalchemy import text

    await session.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok"}


class ClientErrorIn(BaseModel):
    message: str = Field(max_length=500)
    digest: str | None = Field(default=None, max_length=100)
    path: str | None = Field(default=None, max_length=200)
    stack: str | None = Field(default=None, max_length=4000)


@api.post("/client-errors", status_code=204, tags=["infra"], dependencies=[Depends(limit_by_ip("client-error"))],
          summary="Recebe erros da tela (sem dados pessoais) para aparecerem no log/Sentry")
async def client_error(payload: ClientErrorIn, request: Request) -> None:
    rid = getattr(request.state, "request_id", "-")
    logger.warning("erro no navegador path=%s digest=%s rid=%s: %s", payload.path, payload.digest, rid,
                   payload.message[:300])
    capture_message(f"[frontend] {payload.message[:300]} (path={payload.path}, digest={payload.digest})")


api.include_router(auth_router)
api.include_router(workspaces_router)
api.include_router(invites_router)
api.include_router(accounts_router)
api.include_router(categories_router)
api.include_router(transactions_router)
api.include_router(imports_router)
api.include_router(categorization_router)
api.include_router(dashboard_router)
api.include_router(salary_router)
api.include_router(investments_router)
api.include_router(crypto_router)
api.include_router(export_router)
api.include_router(financing_router)
api.include_router(planning_router)
api.include_router(reports_router)
api.include_router(stocks_router)
api.include_router(splits_router)
api.include_router(insights_router)
api.include_router(reminders_router)
api.include_router(goals_router)
api.include_router(wealth_router)
api.include_router(push_router)
api.include_router(fgts_router)
api.include_router(cards_router)
api.include_router(calendar_router)
api.include_router(ask_router)
api.include_router(public_router)
api.include_router(envelopes_router)
api.include_router(openfinance_router)
api.include_router(split_invites_router)

app.include_router(api)
