from collections.abc import AsyncIterator
from typing import Any

from sqlalchemy import MetaData
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from app.core.config import get_settings

# Nomes determinísticos para constraints/índices: as migrações ficam previsíveis.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def _build_engine() -> AsyncEngine:
    settings = get_settings()
    url, connect_args = settings.async_database
    kwargs: dict[str, Any] = {"connect_args": connect_args, "pool_pre_ping": True}
    if settings.environment == "test":
        # Sem pool: cada teste pode rodar em um event loop diferente.
        kwargs["poolclass"] = NullPool
    else:
        # Free tiers do Neon/Supabase têm poucas conexões: pool pequeno.
        kwargs.update(pool_size=5, max_overflow=5, pool_recycle=300)
    return create_async_engine(url, **kwargs)


engine = _build_engine()
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session
