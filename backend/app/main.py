from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.modules.auth.router import router as auth_router
from app.modules.workspaces.router import router as workspaces_router

settings = get_settings()

app = FastAPI(
    title="Porquinho API",
    version="0.1.0",
    description="Gestão financeira pessoal, familiar e de investimentos.",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

api = APIRouter(prefix="/api/v1")


@api.get("/health", tags=["infra"], summary="Healthcheck (usado pelo Render)")
async def health() -> dict[str, str]:
    return {"status": "ok"}


api.include_router(auth_router)
api.include_router(workspaces_router)

app.include_router(api)
