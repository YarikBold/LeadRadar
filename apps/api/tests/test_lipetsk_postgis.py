import asyncio
import os
from datetime import UTC, datetime

import httpx
import pytest
from app.database import connect
from app.main import app
from app.osm import routes
from app.osm.overpass import OverpassError

pytestmark = [
    pytest.mark.anyio,
    pytest.mark.skipif(
        os.getenv("LEADRADAR_TEST_POSTGIS") != "1",
        reason="Needs a disposable PostGIS schema",
    ),
]


@pytest.fixture
def anyio_backend():
    return "asyncio"


async def test_refresh_lock_snapshot_and_filters(monkeypatch):
    async with await connect() as connection:
        probe = await connection.execute("SELECT current_schema() AS name")
        assert (await probe.fetchone())["name"] == "leadradar_lipetsk_test"
        await connection.execute("TRUNCATE osm_lipetsk_objects, osm_lipetsk_snapshot")

    started, resume = asyncio.Event(), asyncio.Event()
    provider_calls = 0

    def node(osm_id, lon=39.5978, **tags):
        return {
            "type": "node",
            "id": osm_id,
            "lat": 52.6088,
            "lon": lon,
            "tags": {"name": f"Синтетический объект {osm_id}", "shop": "books", **tags},
        }

    async def fetch(_):
        nonlocal provider_calls
        provider_calls += 1
        started.set()
        await resume.wait()
        return (
            [
                node(
                    1,
                    rating="4.1",
                    phone="+70000000000",
                    **{"addr:full": "Тестовый адрес, 1"},
                ),
                node(2, url="https://example.invalid"),
                node(3, lon=10.0),
            ],
            datetime.now(UTC),
            "vk_maps",
        )

    monkeypatch.setattr(routes, "fetch_city", fetch)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        prefix = "/api/v1/lipetsk"
        endpoint = f"{prefix}/refresh"
        payload = {"city": "lipetsk"}
        assert (await client.get(f"{prefix}/summary")).json()["snapshot"] is None
        task = asyncio.create_task(client.post(endpoint, json=payload))
        try:
            await asyncio.wait_for(started.wait(), 10)
            competing = await client.post(endpoint, json=payload)
            assert competing.status_code == 409
        finally:
            resume.set()
            update = await task
        assert update.status_code == 200
        assert update.json()["total"] == 2
        assert sum(area["count"] for area in update.json()["districts"]) == 2
        cached = await client.post(endpoint, json=payload)
        assert cached.json()["result"] == "cached"
        assert provider_calls == 1

        filters = {
            "category": "shop=books",
            "website_status": "NOT_TAGGED_IN_OSM",
            "has_phone": "true",
            "has_address": "true",
            "has_rating": "true",
        }
        items = (await client.get(f"{prefix}/businesses", params=filters)).json()
        assert items["total"] == 1
        assert items["items"][0]["osm_id"] == 1
        features = (await client.get(f"{prefix}/map", params=filters)).json()[
            "features"
        ]
        assert len(features) == 1

        async with await connect() as connection:
            await connection.execute("""
                UPDATE osm_lipetsk_snapshot
                SET refreshed_at=now() - interval '25 hours', next_attempt_at=now()
            """)

        async def rate_limit(_):
            raise OverpassError("overpass_rate_limited", 1200)

        monkeypatch.setattr(routes, "fetch_city", rate_limit)
        limited = await client.post(endpoint, json=payload)
        assert limited.status_code == 429
        assert limited.headers["Retry-After"] == "1200"
        assert (await client.get(f"{prefix}/summary")).json()["total"] == 2
