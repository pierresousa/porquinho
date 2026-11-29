import datetime as dt
import uuid
from decimal import Decimal as D

from sqlalchemy import update

from app.core.db import SessionLocal
from app.modules.viewcache import service as viewcache
from app.modules.viewcache.models import CachedView
from app.modules.wealth.models import WealthAsset

API = "/api/v1"


async def test_wealth_is_cached_invalidated_and_refreshed(client, auth, monkeypatch):
    monkeypatch.setattr(viewcache, "ENABLED", True)
    ws = (await client.get(f"{API}/auth/me", headers=auth)).json()["workspaces"][0]["id"]

    first = (await client.get(f"{API}/wealth", headers=auth)).json()
    assert first["cached_at"] is None and D(first["total"]) == 0

    # Mudança por fora da API (sem invalidar): a tela abre com o cálculo guardado.
    async with SessionLocal() as session:
        session.add(WealthAsset(workspace_id=uuid.UUID(ws), kind="carro", name="Carro", value=D("50000")))
        await session.commit()
    cached = (await client.get(f"{API}/wealth", headers=auth)).json()
    assert cached["cached_at"] is not None and D(cached["total"]) == 0

    # Qualquer alteração pela API apaga o guardado: o próximo cálculo já vem certo.
    resp = await client.post(f"{API}/wealth/assets", json={"kind": "moto", "name": "Moto", "value": "10000"},
                             headers=auth)
    assert resp.status_code == 201
    fresh = (await client.get(f"{API}/wealth", headers=auth)).json()
    assert fresh["cached_at"] is None and D(fresh["total"]) == D("60000")

    # Cálculo velho: devolve na hora e recalcula em segundo plano.
    async with SessionLocal() as session:
        session.add(WealthAsset(workspace_id=uuid.UUID(ws), kind="outro", name="Relógio", value=D("1000")))
        await session.execute(update(CachedView).values(computed_at=dt.datetime.now(dt.UTC) - dt.timedelta(hours=1)))
        await session.commit()
    stale = (await client.get(f"{API}/wealth", headers=auth)).json()
    assert D(stale["total"]) == D("60000")
    await viewcache.wait_background()
    updated = (await client.get(f"{API}/wealth", headers=auth)).json()
    assert D(updated["total"]) == D("61000") and updated["cached_at"] is not None

    # refresh=true ignora o guardado.
    assert (await client.get(f"{API}/wealth", params={"refresh": "true"}, headers=auth)).json()["cached_at"] is None
