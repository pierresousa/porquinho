import os

# Precisa vir antes de qualquer import do app (settings e engine são criados no import).
os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL",
    os.environ.get(
        "DATABASE_URL", "postgresql+asyncpg://porquinho:porquinho@localhost:5432/porquinho_test"
    ),
)
os.environ.setdefault("JWT_SECRET", "test-secret-with-enough-length-123")

import pytest_asyncio  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402

from app.core.db import engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402

BASE_URL = "http://api.porquinho.test"


@pytest_asyncio.fixture(autouse=True)
async def _fresh_database():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE_URL) as c:
        yield c


async def register(client: AsyncClient, email: str = "ana@porquinho.com.br", password: str = "senha-forte-123"):
    return await client.post(
        "/api/v1/auth/register",
        json={"name": "Ana Souza", "email": email, "password": password},
    )
