import hashlib
import json
from datetime import UTC, datetime

from psycopg.types.json import Jsonb

from app.leads.engine import assess, configured_weights, score_band
from app.osm.overpass import CITY_ID
from app.osm.quality import ASSESS, HAS_ADDRESS, geometry_params
from app.osm.repository import ATTRIBUTION

SCORING_REVISION = 2
SCORING_LOCK = 880014651
RANK_ORDER = "q.score DESC, b.name, b.osm_type, b.osm_id"
ELIGIBLE = """
    b.website_status = 'NOT_TAGGED_IN_OSM' AND b.has_phone AND b.complete_address
    AND NULLIF(btrim(b.address), '') IS NOT NULL
    AND NOT b.empty_name AND NOT b.suspicious_name AND NOT b.invalid_coordinates
    AND b.category_review IS DISTINCT FROM 'generic'
    AND b.category_review IS DISTINCT FROM 'inconsistent'
    AND q.qualification_type = 'COMMERCIAL'
    AND COALESCE(c.verification_status, 'UNCHECKED') <> 'SITE_FOUND'
    AND COALESCE(c.crm_status, 'NEW') <> 'DO_NOT_CONTACT'
    AND COALESCE(c.contact_status, 'NOT_CONTACTED') <> 'DO_NOT_CONTACT'
"""
SELECT_RESULT = """
    b.id AS business_id, b.name, b.category, b.categories, b.district, b.address,
    b.osm_type, b.osm_id, b.has_phone, b.complete_address, b.website_status,
    ST_X(b.location) AS lon, ST_Y(b.location) AS lat,
    b.fetched_at, q.qualification_type, q.score, q.score_breakdown, q.confidence,
    q.calculated_at, p.phone, p.osm_type AS phone_osm_type, p.osm_id AS phone_osm_id,
    p.collected_at AS phone_collected_at,
    COALESCE(c.verification_status, 'UNCHECKED') AS verification_status,
    c.id AS crm_id, c.crm_status, c.priority, c.favorite
"""


async def rank_context(connection):
    # Both the import and this calculation use a single transaction for data publication.
    await connection.execute("SELECT pg_advisory_xact_lock(%s)", (SCORING_LOCK,))
    cursor = await connection.execute(
        "SELECT * FROM osm_lipetsk_snapshot WHERE relation_id=%s FOR SHARE", (CITY_ID,)
    )
    snapshot = await cursor.fetchone()
    if not snapshot or not snapshot["refreshed_at"]:
        return None, ""
    now = datetime.now(UTC)
    weights = configured_weights()
    cursor = await connection.execute(
        """
        SELECT count(*) AS count, max(collected_at) AS collected_at
        FROM lead_lipetsk_phones WHERE snapshot_at=%s
    """,
        (snapshot["refreshed_at"],),
    )
    phones = await cursor.fetchone()
    key_data = json.dumps(
        [SCORING_REVISION, weights, phones], sort_keys=True, default=str
    )
    key = hashlib.sha256(key_data.encode()).hexdigest()
    cursor = await connection.execute(
        """
        SELECT 1 FROM lead_lipetsk_qualifications
        WHERE snapshot_at=%s AND scoring_key=%s LIMIT 1
    """,
        (snapshot["refreshed_at"], key),
    )
    if await cursor.fetchone():
        return snapshot, key

    cursor = await connection.execute(
        f"""
        SELECT b.*, p.phone IS NOT NULL AS listed_business_phone
        FROM ({ASSESS}) b LEFT JOIN lead_lipetsk_phones p
            ON p.business_id=b.id AND p.snapshot_at=%(snapshot_at)s
        """,
        geometry_params() | {"snapshot_at": snapshot["refreshed_at"]},
    )
    qualifications = []
    for row in await cursor.fetchall():
        kind, score, breakdown, confidence = assess(row, weights)
        qualifications.append(
            {
                "business_id": str(row["id"]),
                "qualification_type": kind,
                "score": score,
                "score_breakdown": breakdown,
                "confidence": confidence,
            }
        )
    await connection.execute(
        """
        INSERT INTO lead_lipetsk_qualifications
            (business_id, qualification_type, score, score_breakdown, confidence,
             calculated_at, snapshot_at, scoring_key)
        SELECT business_id, qualification_type, score, score_breakdown, confidence, %s, %s, %s
        FROM jsonb_to_recordset(%s::jsonb) AS data (
            business_id uuid, qualification_type text, score smallint,
            score_breakdown jsonb, confidence text
        )
        ON CONFLICT (business_id) DO UPDATE SET
            qualification_type=excluded.qualification_type, score=excluded.score,
            score_breakdown=excluded.score_breakdown, confidence=excluded.confidence,
            calculated_at=excluded.calculated_at, snapshot_at=excluded.snapshot_at,
            scoring_key=excluded.scoring_key
    """,
        (now, snapshot["refreshed_at"], key, Jsonb(qualifications)),
    )
    return snapshot, key


def references():
    return f"""
        FROM ({ASSESS}) b
        JOIN lead_lipetsk_qualifications q ON q.business_id=b.id
            AND q.snapshot_at=%(snapshot_at)s AND q.scoring_key=%(scoring_key)s
        LEFT JOIN crm_lipetsk_leads c ON c.business_id=b.id
        LEFT JOIN lead_lipetsk_phones p ON p.business_id=b.id AND p.snapshot_at=q.snapshot_at
    """


def query_params(snapshot, key):
    return geometry_params() | {
        "snapshot_at": snapshot["refreshed_at"],
        "scoring_key": key,
    }


def format_result(row, snapshot):
    return {
        **row,
        "score_band": score_band(row["score"]),
        "source": "OpenStreetMap",
        "source_url": f"https://www.openstreetmap.org/{row['osm_type']}/{row['osm_id']}",
        "phone_source_url": (
            f"https://www.openstreetmap.org/{row['phone_osm_type']}/{row['phone_osm_id']}"
            if row["phone"]
            else None
        ),
        "provider": snapshot["provider"],
        "source_at": snapshot["osm_timestamp"],
    }


async def ranked(connection, snapshot, key, filters, *, scope="top"):
    if not snapshot:
        return []
    params = query_params(snapshot, key) | filters.model_dump()
    params["category"] = filters.category or []
    conditions = [ELIGIBLE]
    if scope == "phones":
        conditions.append("p.phone IS NOT NULL")
    if filters.q:
        conditions.append("strpos(lower(b.name), lower(%(q)s)) > 0")
    if filters.category:
        conditions.append("b.categories && %(category)s::text[]")
    if filters.district:
        conditions.append("b.district=%(district)s")
    conditions.append("q.score BETWEEN %(min_score)s AND %(max_score)s")
    where = " AND ".join(f"({condition})" for condition in conditions)
    # Fetch the complete matching cohort once. Statistics and exported/listed rows share it.
    cursor = await connection.execute(
        f"SELECT {SELECT_RESULT} {references()} WHERE {where} ORDER BY {RANK_ORDER}",
        params,
    )
    return [format_result(row, snapshot) for row in await cursor.fetchall()]


def ordered(rows, sort, limit=None):
    cohort = rows if limit is None else rows[:limit]
    ranked = [dict(row, rank=index) for index, row in enumerate(cohort, 1)]
    if sort == "score_asc":
        return sorted(ranked, key=lambda row: row["score"])
    if sort == "name":
        return sorted(ranked, key=lambda row: row["name"].casefold())
    if sort == "updated":
        return sorted(ranked, key=lambda row: row["fetched_at"], reverse=True)
    return ranked


async def business_detail(connection, snapshot, key, business_id):
    if not snapshot:
        return None
    cursor = await connection.execute(
        f"SELECT {SELECT_RESULT} {references()} WHERE b.id=%(business_id)s",
        query_params(snapshot, key) | {"business_id": business_id},
    )
    row = await cursor.fetchone()
    return format_result(row, snapshot) if row else None


async def audit(connection, snapshot, key):
    if not snapshot:
        return None
    cursor = await connection.execute(
        f"""
        SELECT
            count(*) AS total,
            count(*) FILTER (WHERE b.website_status='NOT_TAGGED_IN_OSM') AS no_site,
            count(*) FILTER (WHERE b.website_status='TAGGED_IN_OSM') AS with_site,
            count(*) FILTER (WHERE NOT b.has_phone) AS without_phone,
            count(*) FILTER (WHERE b.has_phone) AS with_phone,
            count(*) FILTER (WHERE NOT ({HAS_ADDRESS})) AS without_address,
            count(*) FILTER (WHERE ({HAS_ADDRESS})) AS with_address,
            count(*) FILTER (WHERE b.complete_address AND ({HAS_ADDRESS})) AS full_address,
            count(*) FILTER (WHERE b.website_status='NOT_TAGGED_IN_OSM' AND b.complete_address AND ({HAS_ADDRESS})) AS no_site_full_address,
            count(*) FILTER (WHERE b.website_status='NOT_TAGGED_IN_OSM' AND b.has_phone) AS no_site_with_phone,
            count(*) FILTER (WHERE b.website_status='NOT_TAGGED_IN_OSM' AND NOT b.has_phone) AS no_site_without_phone,
            count(*) FILTER (WHERE b.website_status='NOT_TAGGED_IN_OSM' AND ({HAS_ADDRESS})) AS no_site_with_address,
            count(*) FILTER (WHERE b.website_status='NOT_TAGGED_IN_OSM' AND b.has_phone AND ({HAS_ADDRESS})) AS no_site_phone_address,
            count(*) FILTER (WHERE b.website_status='NOT_TAGGED_IN_OSM' AND b.has_phone
                    AND (NOT b.complete_address OR NOT ({HAS_ADDRESS}))) AS no_site_phone_without_full_address,
            count(*) FILTER (WHERE b.website_status='TAGGED_IN_OSM' AND b.has_phone) AS site_with_phone,
            count(*) FILTER (WHERE q.qualification_type='COMMERCIAL') AS commercial,
            count(*) FILTER (WHERE q.qualification_type='NON_COMMERCIAL') AS non_commercial,
            count(*) FILTER (WHERE q.qualification_type='PUBLIC_INSTITUTION') AS public_institution,
            count(*) FILTER (WHERE q.qualification_type='UNCERTAIN') AS uncertain,
            count(*) FILTER (WHERE {ELIGIBLE}) AS qualified
        {references()}
        """,
        query_params(snapshot, key),
    )
    return {
        "counts": await cursor.fetchone(),
        "snapshot": snapshot,
        "attribution": ATTRIBUTION,
    }


def metrics(rows):
    total = len(rows)
    return {
        "total": total,
        "with_phone": sum(row["has_phone"] for row in rows),
        "full_address": sum(row["complete_address"] for row in rows),
        "very_promising": sum(row["score"] >= 80 for row in rows),
        "average_score": round(sum(row["score"] for row in rows) / total, 2)
        if total
        else None,
        "maximum_score": max((row["score"] for row in rows), default=None),
        "with_exportable_phone": sum(bool(row["phone"]) for row in rows),
    }
