"""One-off backend audit against the historical version of the stored VK snapshot."""

import asyncio
import json
import math
import os

import httpx
from psycopg.types.json import Jsonb

from app.database import connect
from app.osm.normalize import transform
from app.osm.overpass import CITY_ID, PRIMARY, OverpassError, request_city
from app.osm.phone_quality import phone_quality
from app.osm.repository import REFRESH_LOCK, snapshot_state


async def audit():
    async with await connect() as connection:
        cursor = await connection.execute(
            "SELECT pg_try_advisory_lock(%s) AS acquired", (REFRESH_LOCK,)
        )
        if not (await cursor.fetchone())["acquired"]:
            raise SystemExit("An import or audit is already running")
        state = await snapshot_state(connection)
        if not state or not state["refreshed_at"]:
            raise SystemExit("Import a snapshot first")
        if state["phone_quality"] is not None:
            return state["phone_quality"]
        if state["provider"] != "vk_maps":
            raise SystemExit("Historical VK audit requires a VK snapshot")

        cursor = await connection.execute("""
            SELECT id::text, canonical_id::text, tags, has_phone,
                   ST_X(location) AS lon, ST_Y(location) AS lat
            FROM osm_lipetsk_objects
        """)
        stored = {row["id"]: row for row in await cursor.fetchall()}
        async with httpx.AsyncClient(
            headers={
                "User-Agent": "LeadRadar-RU/1.0 (+https://github.com/YarikBold/LeadRadar)"
            },
            timeout=httpx.Timeout(60.0, connect=8.0),
            verify=os.getenv("OVERPASS_CA_BUNDLE") or True,
        ) as client:
            try:
                elements, _ = await request_city(
                    client, PRIMARY, at=state["osm_timestamp"]
                )
            except OverpassError as exc:
                raise SystemExit(f"Historical VK query failed: {exc.code}") from None
        matched = {}
        for element in elements:
            item = transform(element)
            if item and item["id"] in stored:
                row = stored[item["id"]]
                if any(
                    item["tags"].get(key) != value for key, value in row["tags"].items()
                ) or any(
                    not math.isclose(item[key], row[key], rel_tol=0, abs_tol=1e-7)
                    for key in ("lon", "lat")
                ):
                    raise SystemExit(
                        "Historical tags or coordinates differ from the snapshot"
                    )
                matched[item["id"]] = item
        if len(elements) != state["fetched"] or matched.keys() != stored.keys():
            raise SystemExit("Historical response does not match the stored snapshot")
        canonical = {item_id: row["canonical_id"] for item_id, row in stored.items()}
        tagged = {
            canonical[item_id] for item_id, row in matched.items() if row["has_phone"]
        }
        if tagged != {
            item_id
            for item_id, row in stored.items()
            if row["canonical_id"] == item_id and row["has_phone"]
        }:
            raise SystemExit("Historical phone coverage differs from the snapshot")
        counts = phone_quality(matched.values(), canonical)
        await connection.execute(
            "UPDATE osm_lipetsk_snapshot SET phone_quality=%s WHERE relation_id=%s",
            (Jsonb(counts), CITY_ID),
        )
        return counts


if __name__ == "__main__":
    print(json.dumps(asyncio.run(audit()), ensure_ascii=False))
