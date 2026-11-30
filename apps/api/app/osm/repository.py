from contextlib import asynccontextmanager

from psycopg.types.json import Jsonb

from app.osm.overpass import CITY, CITY_ID, DISTRICTS
from app.osm.quality import ASSESS, HAS_ADDRESS, audit_details, geometry_params

REFRESH_LOCK = 880014650

ATTRIBUTION = {
    "text": "© OpenStreetMap contributors",
    "url": "https://www.openstreetmap.org/copyright",
    "license": "ODbL 1.0",
}

SPATIAL_ASSIGNMENT = """
WITH city AS (SELECT ST_GeomFromGeoJSON(%s::jsonb) AS geometry),
districts AS (
    SELECT properties->>'name' AS name, ST_GeomFromGeoJSON(geometry) AS geometry
    FROM jsonb_to_recordset(%s::jsonb) AS row(properties jsonb, geometry jsonb)
), points AS (
    SELECT id, ST_SetSRID(ST_MakePoint(lon, lat), 4326) AS geometry
    FROM jsonb_to_recordset(%s::jsonb) AS row(id uuid, lon float8, lat float8)
)
SELECT points.id::text AS id, (
    SELECT districts.name FROM districts
    WHERE ST_Covers(districts.geometry, points.geometry)
    ORDER BY ST_Contains(districts.geometry, points.geometry) DESC, name LIMIT 1
) AS district
FROM points, city WHERE ST_Covers(city.geometry, points.geometry)
"""

UPSERT = """
INSERT INTO osm_lipetsk_objects (
    id, osm_type, osm_id, canonical_id, name, category, categories, district,
    location, tags, website_status, has_phone, address, rating, fetched_at
)
SELECT id, osm_type, osm_id, canonical_id, name, category, categories, district,
       ST_SetSRID(ST_MakePoint(lon, lat), 4326), tags, website_status,
       has_phone, address, rating, %(fetched_at)s
FROM jsonb_to_recordset(%(rows)s::jsonb) AS row (
    id uuid, osm_type text, osm_id bigint, canonical_id uuid, name text, category text,
    categories text[], district text, lon float8, lat float8, tags jsonb,
    website_status text, has_phone bool, address text, rating numeric
)
ON CONFLICT (id) DO UPDATE SET
    canonical_id = excluded.canonical_id, name = excluded.name,
    category = excluded.category, categories = excluded.categories,
    district = excluded.district, location = excluded.location, tags = excluded.tags,
    website_status = excluded.website_status, has_phone = excluded.has_phone,
    address = excluded.address, rating = excluded.rating, fetched_at = excluded.fetched_at
"""

OBJECT_COLUMNS = """
id, osm_type, osm_id, name, category, categories, district, website_status,
has_phone, address, rating, ST_X(location) AS lon, ST_Y(location) AS lat, fetched_at
"""


async def spatially_filter(connection, records):
    points = [{key: row[key] for key in ("id", "lon", "lat")} for row in records]
    cursor = await connection.execute(
        SPATIAL_ASSIGNMENT, (Jsonb(CITY["geometry"]), Jsonb(DISTRICTS), Jsonb(points))
    )
    districts = {row["id"]: row["district"] for row in await cursor.fetchall()}
    return [
        dict(row, district=districts[row["id"]])
        for row in records
        if row["id"] in districts
    ]


async def snapshot_state(connection):
    cursor = await connection.execute(
        "SELECT * FROM osm_lipetsk_snapshot WHERE relation_id = %s", (CITY_ID,)
    )
    return await cursor.fetchone()


async def replace_snapshot(
    connection,
    records,
    now,
    osm_timestamp,
    provider,
    fetched,
    next_attempt,
    phone_counts,
):
    async with connection.transaction():
        await connection.execute(UPSERT, {"rows": Jsonb(records), "fetched_at": now})
        await connection.execute(
            "DELETE FROM osm_lipetsk_objects WHERE fetched_at <> %s", (now,)
        )
        await connection.execute(
            """
            UPDATE osm_lipetsk_snapshot
            SET refreshed_at=%s, osm_timestamp=%s, provider=%s, fetched=%s,
                next_attempt_at=%s, last_error=NULL, phone_quality=%s
            WHERE relation_id=%s
            """,
            (
                now,
                osm_timestamp,
                provider,
                fetched,
                next_attempt,
                Jsonb(phone_counts),
                CITY_ID,
            ),
        )


async def summary(connection):
    async with connection.transaction():
        await connection.execute(
            "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
        )
        return await snapshot_summary(connection)


async def quality_report(connection):
    async with connection.transaction():
        await connection.execute(
            "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
        )
        data = await snapshot_summary(connection)
        return {"summary": data, **await audit_details(connection)}


async def snapshot_summary(connection):
    snapshot = await snapshot_state(connection)
    cursor = await connection.execute("""
        SELECT count(*) AS retained, count(*) FILTER (WHERE id=canonical_id) AS total,
               count(*) FILTER (
                   WHERE id=canonical_id AND website_status='NOT_TAGGED_IN_OSM'
               ) AS without_website,
               count(*) FILTER (WHERE id=canonical_id AND NOT has_phone) AS without_phone
        FROM osm_lipetsk_objects
    """)
    totals = await cursor.fetchone()
    cursor = await connection.execute("""
        SELECT tag.value AS category, count(*) AS count
        FROM osm_lipetsk_objects, unnest(categories) AS tag(value)
        WHERE id=canonical_id GROUP BY tag.value ORDER BY count DESC, tag.value
    """)
    categories = await cursor.fetchall()
    cursor = await connection.execute("""
        SELECT district, count(*) AS count FROM osm_lipetsk_objects
        WHERE id=canonical_id GROUP BY district
    """)
    counts = {row["district"]: row["count"] for row in await cursor.fetchall()}
    districts = [
        {
            "district": feature["properties"]["name"],
            "count": counts.get(feature["properties"]["name"], 0),
        }
        for feature in DISTRICTS
    ]
    if None in counts:
        districts.append({"district": None, "count": counts[None]})
    return {
        **totals,
        "with_website": totals["total"] - totals["without_website"],
        "categories": categories,
        "districts": districts,
        "snapshot": snapshot,
        "attribution": ATTRIBUTION,
    }


def predicates(filters):
    where = ["id = canonical_id"]
    if filters.potential_lead:
        where.append("potential_lead")
    if filters.phone_and_full_address:
        where.extend(("has_phone", "complete_address", HAS_ADDRESS))
    if filters.category:
        where.append("categories @> ARRAY[%(category)s]::text[]")
    if filters.district:
        where.append("district = %(district)s")
    if filters.without_phone:
        where.append("NOT has_phone")
    if filters.website_status:
        where.append("website_status = %(website_status)s")
    for key, clause in (
        ("has_phone", "has_phone"),
        ("has_address", HAS_ADDRESS),
        ("has_rating", "rating IS NOT NULL"),
    ):
        if getattr(filters, key):
            where.append(clause)
    return " AND ".join(where)


def source(filters):
    if filters.potential_lead or filters.phone_and_full_address:
        return f"({ASSESS}) AS qualified", geometry_params()
    return "osm_lipetsk_objects", {}


class SnapshotChanged(Exception):
    """The client requested an earlier version of the catalog."""


@asynccontextmanager
async def read_snapshot(connection, expected):
    async with connection.transaction():
        await connection.execute(
            "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
        )
        if expected is not None:
            state = await snapshot_state(connection)
            if not state or state["refreshed_at"] != expected:
                raise SnapshotChanged
        yield


async def businesses(connection, filters, limit, offset):
    where = predicates(filters)
    table, extra = source(filters)
    params = filters.model_dump() | extra | {"limit": limit, "offset": offset}
    async with read_snapshot(connection, filters.snapshot_at):
        cursor = await connection.execute(
            f"SELECT count(*) AS total FROM {table} WHERE {where}", params
        )
        total = (await cursor.fetchone())["total"]
        cursor = await connection.execute(
            f"""
            SELECT {OBJECT_COLUMNS} FROM {table} WHERE {where}
            ORDER BY name, osm_type, osm_id LIMIT %(limit)s OFFSET %(offset)s
            """,
            params,
        )
        return {
            "items": await cursor.fetchall(),
            "total": total,
            "attribution": ATTRIBUTION,
        }


async def map_features(connection, filters):
    table, extra = source(filters)
    async with read_snapshot(connection, filters.snapshot_at):
        cursor = await connection.execute(
            f"""
            SELECT id, name, website_status, ST_X(location) AS lon, ST_Y(location) AS lat
            FROM {table} WHERE {predicates(filters)}
            """,
            filters.model_dump() | extra,
        )
        rows = await cursor.fetchall()
    return {
        "type": "FeatureCollection",
        "attribution": ATTRIBUTION,
        "features": [
            {
                "type": "Feature",
                "id": str(row["id"]),
                "geometry": {"type": "Point", "coordinates": [row["lon"], row["lat"]]},
                "properties": {
                    "name": row["name"],
                    "website_status": row["website_status"],
                },
            }
            for row in rows
        ],
    }
