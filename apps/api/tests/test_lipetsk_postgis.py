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


async def test_quality_counts_map_table_and_crm_survive_refresh(monkeypatch):
    async with await connect() as connection:
        cursor = await connection.execute("SELECT current_schema() AS name")
        assert (await cursor.fetchone())["name"] == "leadradar_lipetsk_test"
        await connection.execute(
            "TRUNCATE osm_lipetsk_objects, osm_lipetsk_snapshot, crm_lipetsk_leads"
        )

    point = {"lon": 39.5978, "lat": 52.6088}
    address = {"addr:street": "Тестовая улица", "addr:housenumber": "1"}
    telephone = {"phone": "+70000000000"}

    def point_of_interest(osm_id, *, osm_type="node", name="Мастерская", tags=None):
        coords = point if osm_type == "node" else {"center": point}
        return {
            "type": osm_type,
            "id": osm_id,
            **coords,
            "tags": {"name": name, **tags},
        }

    rows = [
        point_of_interest(1, tags={"shop": "books", **address, **telephone}),
        point_of_interest(
            2, osm_type="way", tags={"shop": "books", **address, **telephone}
        ),
        point_of_interest(
            3,
            osm_type="relation",
            tags={
                "shop": "books",
                **address,
                "addr:unit": "2",
                **telephone,
            },
        ),
        point_of_interest(4, tags={"shop": "books", **address}),
        point_of_interest(
            5, tags={"shop": "books", "addr:housenumber": "1", **telephone}
        ),
        point_of_interest(
            6,
            tags={
                "shop": "books",
                "website": "https://example.invalid",
                **telephone,
            },
        ),
        point_of_interest(7, tags={"office": "government", **address, **telephone}),
        point_of_interest(8, tags={"shop": "yes"}),
        point_of_interest(
            9, name="???", tags={"shop": "books", **address, **telephone}
        ),
        point_of_interest(10, tags={"shop": "books"}),
    ]

    async def fetch(_):
        return rows, datetime.now(UTC), "vk_maps"

    monkeypatch.setattr(routes, "fetch_city", fetch)
    prefix = "/api/v1/lipetsk"
    endpoint = f"{prefix}/refresh"
    payload = {"city": "lipetsk"}
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        empty = (await client.get(f"{prefix}/quality")).json()
        assert empty["counts"]["potential_leads"] == 0
        assert empty["summary"]["snapshot"] is None
        result = await client.post(endpoint, json=payload)
        assert result.status_code == 200
        assert result.json()["total"] == 10
        async with await connect() as connection:
            await connection.execute("""
                UPDATE osm_lipetsk_objects
                SET name='', category='shop=wrong', location=ST_SetSRID(ST_MakePoint(0, 0), 4326)
                WHERE osm_id=10
            """)
        report = (await client.get(f"{prefix}/quality")).json()
        assert report["counts"] == {
            "no_site_with_phone": 6,
            "no_site_without_phone": 3,
            "no_site_with_address": 7,
            "no_site_with_phone_and_address": 6,
            "site_with_phone": 1,
            "no_site_with_phone_and_complete_address": 5,
            "potential_leads": 3,
            "empty_names": 1,
            "suspicious_names": 1,
            "inconsistent_categories": 1,
            "generic_categories": 1,
            "public_or_community_categories": 1,
            "invalid_coordinates": 1,
            "missing_addresses": 3,
            "incomplete_addresses": 1,
        }
        assert (await client.get(f"{prefix}/summary")).json() == report["summary"]
        assert report["summary"]["snapshot"]["phone_quality"]["repeated_numbers"] == 1
        assert (
            report["summary"]["snapshot"]["phone_quality"][
                "organizations_with_repeated_phone"
            ]
            == 7
        )
        assert not report["duplicate_groups"]
        assert any(
            {pair["left_type"], pair["right_type"]} == {"way", "relation"}
            for pair in report["duplicate_candidates"]
        )
        filters = {
            "potential_lead": "true",
            "snapshot_at": report["summary"]["snapshot"]["refreshed_at"],
            "category": "shop=books",
            "has_phone": "true",
        }
        features = (await client.get(f"{prefix}/map", params=filters)).json()[
            "features"
        ]
        paged = [
            (
                await client.get(
                    f"{prefix}/businesses",
                    params=filters
                    | {
                        "limit": 1,
                        "offset": offset,
                    },
                )
            ).json()
            for offset in range(3)
        ]
        assert all(
            page["total"] == report["counts"]["potential_leads"] for page in paged
        )
        assert {feature["id"] for feature in features} == {
            page["items"][0]["id"] for page in paged
        }
        assert {page["items"][0]["osm_type"] for page in paged} == {
            "node",
            "way",
            "relation",
        }
        contradictory = (
            await client.get(
                f"{prefix}/businesses",
                params=filters
                | {
                    "without_phone": "true",
                },
            )
        ).json()
        assert contradictory == {
            "items": [],
            "total": 0,
            "attribution": report["summary"]["attribution"],
        }

        async with await connect() as connection:
            await connection.execute("""
                INSERT INTO crm_lipetsk_leads (business_id, website_status, notes)
                SELECT id, website_status, 'Сохранённая заметка'
                FROM osm_lipetsk_objects WHERE osm_id=1
            """)
            await connection.execute("""
                UPDATE osm_lipetsk_snapshot
                SET refreshed_at=now() - interval '25 hours', next_attempt_at=now()
            """)
        rows.pop(0)
        assert (await client.post(endpoint, json=payload)).status_code == 200
        stale = {"snapshot_at": report["summary"]["snapshot"]["refreshed_at"]}
        for path in ("/map", "/businesses"):
            response = await client.get(prefix + path, params=stale)
            assert response.status_code == 409
            assert response.json() == {"detail": "snapshot_changed"}
        async with await connect() as connection:
            cursor = await connection.execute("""
                SELECT notes, verification_status, contact_status, crm_status,
                       lead_score, last_checked_at, b.id AS current_id
                FROM crm_lipetsk_leads crm LEFT JOIN osm_lipetsk_objects b ON b.id=crm.business_id
            """)
            assert await cursor.fetchone() == {
                "notes": "Сохранённая заметка",
                "verification_status": "UNCHECKED",
                "contact_status": "NOT_CONTACTED",
                "crm_status": "NEW",
                "lead_score": None,
                "last_checked_at": None,
                "current_id": None,
            }
