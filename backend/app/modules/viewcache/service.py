"""Guarda o último cálculo das telas pesadas e atualiza em segundo plano.

- Abriu a tela e há cálculo com menos de ``fresh`` → devolve na hora.
- Há cálculo mais velho → devolve na hora (com a data) e recalcula em segundo plano.
- Não há cálculo (primeira vez ou houve alteração) → calcula agora e guarda.

Qualquer alteração (POST/PUT/PATCH/DELETE) no espaço apaga os cálculos guardados dele.
"""

import asyncio
import datetime as dt
import logging
import os
import uuid
from collections.abc import Awaitable, Callable
from typing import TypeVar

from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import SessionLocal
from app.modules.viewcache.models import CachedView

logger = logging.getLogger(__name__)
M = TypeVar("M", bound=BaseModel)
Compute = Callable[[AsyncSession, uuid.UUID], Awaitable[M]]

ENABLED = os.environ.get("VIEW_CACHE", "1") != "0"  # os testes desligam, exceto os do próprio cache
_invalidated: dict[uuid.UUID, dt.datetime] = {}
_running: set[tuple[uuid.UUID, str]] = set()
_tasks: set[asyncio.Task] = set()


def _now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


async def invalidate(workspace_id: uuid.UUID, session: AsyncSession | None = None) -> None:
    """Limpa os cálculos guardados do espaço e dos espaços ligados a ele por contas em comum.

    Com ``session`` (a da própria requisição), usa a mesma conexão: abrir uma segunda conexão
    por requisição esgotava o pool quando chegavam vários lançamentos ao mesmo tempo.
    """
    _invalidated[workspace_id] = _now()
    from app.modules.accounts.visibility import linked_workspaces

    try:
        if session is not None:
            async with session.begin_nested():  # se falhar, não estraga a transação da requisição
                ids = {workspace_id} | await linked_workspaces(session, workspace_id)
                await session.execute(delete(CachedView).where(CachedView.workspace_id.in_(ids)))
        else:
            async with SessionLocal() as own:
                ids = {workspace_id} | await linked_workspaces(own, workspace_id)
                await own.execute(delete(CachedView).where(CachedView.workspace_id.in_(ids)))
                await own.commit()
        for ws in ids:
            _invalidated[ws] = _invalidated[workspace_id]
    except Exception:  # pragma: no cover — cache nunca derruba a requisição
        logger.exception("Falha ao limpar cache de telas")


async def _store(session: AsyncSession, workspace_id: uuid.UUID, key: str, value: BaseModel,
                 started: dt.datetime) -> None:
    if _invalidated.get(workspace_id, dt.datetime.min.replace(tzinfo=dt.UTC)) > started:
        return  # houve alteração durante o cálculo: não guarda resultado velho
    payload = value.model_dump(mode="json")
    stmt = insert(CachedView).values(workspace_id=workspace_id, key=key, payload=payload, computed_at=started)
    await session.execute(stmt.on_conflict_do_update(
        index_elements=[CachedView.workspace_id, CachedView.key],
        set_={"payload": payload, "computed_at": started},
    ))


async def _refresh(workspace_id: uuid.UUID, key: str, compute: Compute) -> None:
    started = _now()
    try:
        async with SessionLocal() as session:
            value = await compute(session, workspace_id)
            await _store(session, workspace_id, key, value, started)
            await session.commit()
    except Exception:
        logger.exception("Falha ao recalcular %s em segundo plano", key)
    finally:
        _running.discard((workspace_id, key))


async def get(session: AsyncSession, workspace_id: uuid.UUID, key: str, model: type[M], compute: Compute,
              fresh: dt.timedelta, refresh: bool = False) -> M:
    if not ENABLED:
        value = await compute(session, workspace_id)
        await session.commit()
        return value
    row = None if refresh else await session.scalar(
        select(CachedView).where(CachedView.workspace_id == workspace_id, CachedView.key == key))
    if row is not None:
        try:
            value = model.model_validate(row.payload)
        except Exception:  # formato mudou numa atualização do app
            value = None
        if value is not None:
            if _now() - row.computed_at > fresh and (workspace_id, key) not in _running:
                _running.add((workspace_id, key))
                task = asyncio.create_task(_refresh(workspace_id, key, compute))
                _tasks.add(task)
                task.add_done_callback(_tasks.discard)
            if hasattr(value, "cached_at"):
                value.cached_at = row.computed_at
            return value
    started = _now()
    value = await compute(session, workspace_id)
    await _store(session, workspace_id, key, value, started)
    await session.commit()
    return value


async def wait_background() -> None:
    """Para testes: espera os recálculos em andamento."""
    while _tasks:
        await asyncio.gather(*list(_tasks), return_exceptions=True)
