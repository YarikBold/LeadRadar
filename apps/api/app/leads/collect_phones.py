"""Resolve approved public business phones for shortlisted IDs in the stored snapshot."""

import asyncio
import json
import os
import re
from collections import defaultdict
from datetime import UTC

import httpx

from app.database import connect
from app.leads import ranking
from app.leads.schemas import RankFilters
from app.osm.normalize import phone_numbers
from app.osm.overpass import PRIMARY, OverpassError, request_city
from app.osm.repository import REFRESH_LOCK, snapshot_state

MAX_SOURCE_OBJECTS = 150


def approved_phone(tags):
    # Fixed-location and business toll-free numbers only; mobile values stay out of storage.
    values = phone_numbers(
        {
            key: value
            for key, value in tags.items()
            if key in {"phone", "contact:phone"} and isinstance(value, str)
        }
    )
    accepted = sorted(
        value for value in values if re.fullmatch(r"7[348][0-9]{9}", value)
    )
    return "+" + accepted[0] if accepted else None


def phone_query(rows, at):
    by_type = defaultdict(set)
    for row in rows:
        by_type[row["osm_type"]].add(row["osm_id"])
    selectors = "".join(
        f"{kind}(id:{','.join(map(str, sorted(ids)))});"
        for kind, ids in sorted(by_type.items())
    )
    stamp = at.astimezone(UTC).isoformat().replace("+00:00", "Z")
    return f'[out:json][timeout:25][date:"{stamp}"];({selectors});out tags;out count;'


async def collect():
    async with await connect() as connection:
        cursor = await connection.execute(
            "SELECT pg_try_advisory_lock(%s) AS locked", (REFRESH_LOCK,)
        )
        if not (await cursor.fetchone())["locked"]:
            raise SystemExit("Another OSM operation is in progress")
        async with connection.transaction():
            snapshot, key = await ranking.rank_context(connection)
            if (
                not snapshot
                or snapshot["provider"] != "vk_maps"
                or not snapshot["osm_timestamp"]
            ):
                raise SystemExit("A timestamped VK snapshot is required")
            leads = await ranking.ranked(connection, snapshot, key, RankFilters())
            cursor = await connection.execute(
                """
                SELECT canonical_id, osm_type, osm_id, tags
                FROM osm_lipetsk_objects WHERE canonical_id=ANY(%s)
                ORDER BY canonical_id, (id=canonical_id) DESC, osm_type, osm_id
            """,
                ([lead["business_id"] for lead in leads],),
            )
            rows = await cursor.fetchall()
        if not rows:
            return {"checked": 0, "available": 0}
        if len(rows) > MAX_SOURCE_OBJECTS:
            raise SystemExit("The shortlisted ID query exceeds the audit limit")
        async with httpx.AsyncClient(
            headers={
                "User-Agent": "LeadRadar-RU/1.0 (+https://github.com/YarikBold/LeadRadar)"
            },
            timeout=httpx.Timeout(35, connect=8),
            verify=os.getenv("OVERPASS_CA_BUNDLE") or True,
        ) as client:
            try:
                elements, _ = await request_city(
                    client, PRIMARY, query=phone_query(rows, snapshot["osm_timestamp"])
                )
            except OverpassError as error:
                raise SystemExit(f"Phone lookup failed: {error.code}") from None
        found = {
            (element["type"], element["id"]): element.get("tags", {})
            for element in elements
        }
        if found.keys() != {(row["osm_type"], row["osm_id"]) for row in rows}:
            raise SystemExit("Historical source IDs do not match the shortlist")
        numbers = {}
        for row in rows:
            tags = found[(row["osm_type"], row["osm_id"])]
            if any(
                not isinstance(tags.get(key), str) or tags[key].strip() != value
                for key, value in row["tags"].items()
                if key != "business_contact_available"
            ):
                raise SystemExit("Historical tags do not match the shortlist")
            number = approved_phone(tags)
            if number:
                numbers.setdefault(
                    row["canonical_id"], (number, row["osm_type"], row["osm_id"])
                )
        async with connection.transaction():
            current = await snapshot_state(connection)
            if current["refreshed_at"] != snapshot["refreshed_at"]:
                raise SystemExit("Catalog changed during lookup")
            for business_id, (number, kind, osm_id) in numbers.items():
                await connection.execute(
                    """
                    INSERT INTO lead_lipetsk_phones (business_id, snapshot_at, phone, osm_type, osm_id)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (business_id) DO UPDATE SET snapshot_at=excluded.snapshot_at,
                        phone=excluded.phone, osm_type=excluded.osm_type, osm_id=excluded.osm_id,
                        collected_at=now()
                """,
                    (business_id, current["refreshed_at"], number, kind, osm_id),
                )
        return {"checked": len(leads), "available": len(numbers)}


if __name__ == "__main__":
    print(json.dumps(asyncio.run(collect())))
