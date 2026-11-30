"""Load isolated synthetic browser fixtures into a fresh E2E database."""

import asyncio
import os
from datetime import UTC, datetime

from app.database import connect
from app.osm import routes


async def seed():
    if os.getenv("LEADRADAR_E2E") != "1":
        raise RuntimeError(
            "The browser fixture requires an explicitly enabled test database"
        )
    async with await connect() as connection:
        cursor = await connection.execute("""
            SELECT EXISTS (SELECT 1 FROM osm_lipetsk_objects)
                OR EXISTS (SELECT 1 FROM osm_lipetsk_snapshot)
                OR EXISTS (SELECT 1 FROM crm_lipetsk_leads) AS populated
        """)
        if (await cursor.fetchone())["populated"]:
            raise RuntimeError("The browser fixture requires an empty database")

    full = {"addr:street": "Тестовая", "addr:housenumber": "4"}
    phone = {"phone": "+78000000000"}

    def node(osm_id, name, tags):
        return {
            "type": "node",
            "id": osm_id,
            "lat": 52.6088,
            "lon": 39.5978,
            "tags": {"name": name, **tags},
        }

    async def fetch(_):
        return (
            [
                node(1, "Тестовое кафе", {"amenity": "cafe", **full, **phone}),
                node(
                    2,
                    "Тестовая мастерская без телефона",
                    {"craft": "shoemaker", **full},
                ),
                node(
                    3,
                    "Тестовый магазин с сайтом",
                    {
                        "shop": "books",
                        "website": "https://example.invalid",
                        **full,
                        **phone,
                    },
                ),
                node(4, "Тестовый книжный", {"shop": "books", **full, **phone}),
                node(5, "Тестовый филиал", {"shop": "books", **full, **phone}),
                node(6, "Тестовый домен", {"shop": "books", **full, **phone}),
                node(
                    7,
                    "Тестовый клуб",
                    {"leisure": "sports_centre", **full, "contact:mobile": "уточнить"},
                ),
                node(
                    8, "Тестовое ведомство", {"office": "government", **full, **phone}
                ),
            ],
            datetime.now(UTC),
            "vk_maps",
        )

    routes.fetch_city = fetch
    await routes.refresh(routes.RefreshRequest(city="lipetsk"))
    async with await connect() as connection, connection.transaction():
        await connection.execute("""
            INSERT INTO lead_lipetsk_phones (business_id, snapshot_at, phone, osm_type, osm_id)
            SELECT id, fetched_at, '+78000000000', osm_type, osm_id
            FROM osm_lipetsk_objects WHERE osm_id=4
        """)
        await connection.execute("""
            INSERT INTO lead_lipetsk_reviews (business_id, kind, decision, reason, source_url)
            SELECT id, 'WEBSITE', CASE osm_id WHEN 5 THEN 'CHAIN_WEBSITE_REVIEW' ELSE 'UNVERIFIED' END,
                   'Источник для изолированного теста', 'https://example.com'
            FROM osm_lipetsk_objects WHERE osm_id IN (5, 6)
        """)


asyncio.run(seed())
