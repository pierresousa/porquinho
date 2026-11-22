from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.modules.accounts.router import router as accounts_router
from app.modules.auth.router import router as auth_router
from app.modules.categories.router import router as categories_router
from app.modules.categories.seed import ensure_system_categories
from app.modules.categorization.router import router as categorization_router
from app.modules.crypto.router import internal_router
from app.modules.crypto.router import router as crypto_router
from app.modules.dashboard.router import router as dashboard_router
from app.modules.imports.router import router as imports_router
from app.modules.investments.router import router as investments_router
from app.modules.salary.router import router as salary_router
from app.modules.transactions.router import router as transactions_router
from app.modules.workspaces.router import invites_router
from app.modules.workspaces.router import router as workspaces_router
from app.shared.errors import AppError

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # Sincroniza as categorias padrão a cada start (idempotente).
    async with SessionLocal() as session:
        await ensure_system_categories(session)
        await session.commit()
    yield


app = FastAPI(
    title="Porquinho API",
    version="0.9.0",
    description="Gestão financeira pessoal, familiar e de investimentos.",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AppError)
async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


api = APIRouter(prefix="/api/v1")


@api.get("/health", tags=["infra"], summary="Healthcheck (usado pelo Render)")
async def health() -> dict[str, str]:
    return {"status": "ok"}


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
api.include_router(internal_router)

app.include_router(api)
