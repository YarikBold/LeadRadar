from unittest.mock import AsyncMock

import httpx
import psycopg
import pytest
from app import main

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=main.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def test_health_is_independent_of_infrastructure(client, monkeypatch):
    postgis = AsyncMock(side_effect=psycopg.OperationalError("private"))
    monkeypatch.setattr(main, "check_postgis", postgis)

    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    postgis.assert_not_awaited()


async def test_ready_checks_both_dependencies(client, monkeypatch):
    postgis = AsyncMock()
    redis = AsyncMock()
    monkeypatch.setattr(main, "check_postgis", postgis)
    monkeypatch.setattr(main, "check_redis", redis)

    response = await client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"postgis": "ok", "redis": "ok"},
    }
    postgis.assert_awaited_once()
    redis.assert_awaited_once()


async def test_ready_returns_safe_diagnostics_when_dependency_fails(
    client, monkeypatch
):
    monkeypatch.setattr(
        main,
        "check_postgis",
        AsyncMock(side_effect=psycopg.OperationalError("private")),
    )
    monkeypatch.setattr(main, "check_redis", AsyncMock())

    response = await client.get("/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "checks": {"postgis": "unavailable", "redis": "ok"},
    }
