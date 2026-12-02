import datetime as dt

from app.core.db import SessionLocal
from app.modules.public import service
from tests.test_planning_reports import _account, _tx

API = "/api/v1"


async def test_active_users_counts_real_actions(client, auth):
    service._cache.clear()
    # Cadastrado mas sem fazer nada: não conta.
    assert (await client.get(f"{API}/public/stats")).json() == {"active_users": 0, "days": 30}

    acc = await _account(client, auth)
    await _tx(client, auth, acc, dt.date.today(), "-10.00", "expense", "Padaria")
    service._cache.clear()
    data = (await client.get(f"{API}/public/stats")).json()
    assert data["active_users"] == 1

    # Daqui a 31 dias, sem novas ações, deixa de contar.
    async with SessionLocal() as session:
        later = dt.datetime.now(dt.UTC) + dt.timedelta(days=31)
        assert await service.count_active_users(session, later) == 0
