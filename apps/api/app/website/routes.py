from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from app.database import connect
from app.website.checker import UnsafeURL, inspect_candidate, parse_url

router = APIRouter(prefix="/api/v1/lipetsk/organizations", tags=["Website checks"])


class ObservationRequest(BaseModel):
    method: Literal["OSM", "PUBLIC_SEARCH", "OPERATOR"] = "OSM"
    candidate_url: str | None = Field(default=None, max_length=2048)
    source_url: str | None = Field(default=None, max_length=2048)


async def recent_checks(connection, business_id):
    cursor = await connection.execute(
        """
        SELECT * FROM lead_lipetsk_website_checks WHERE business_id=%s
        ORDER BY checked_at DESC, id LIMIT 100
    """,
        (business_id,),
    )
    return await cursor.fetchall()


async def save_observation(connection, business_id, method, source, result):
    cursor = await connection.execute(
        """
        INSERT INTO lead_lipetsk_website_checks
          (business_id, method, source_url, candidate_url, final_url, site_kind,
           access_status, http_status, evidence)
        VALUES (%(business_id)s, %(method)s, %(source_url)s,
                %(candidate_url)s, %(final_url)s, %(site_kind)s,
                %(access_status)s, %(http_status)s, %(evidence)s)
        RETURNING *
    """,
        result
        | {
            "business_id": business_id,
            "method": method,
            "source_url": source,
            "evidence": Jsonb(result["evidence"]),
        },
    )
    return await cursor.fetchone()


def no_candidate(reason):
    return {
        "candidate_url": None,
        "final_url": None,
        "site_kind": "UNKNOWN",
        "access_status": "NO_CANDIDATE",
        "http_status": None,
        "evidence": {"reason": reason},
    }


async def observe(connection, business_id, request):
    cursor = await connection.execute(
        """
        SELECT name, address, tags, osm_type, osm_id FROM osm_lipetsk_objects
        WHERE id=%s AND id=canonical_id
    """,
        (business_id,),
    )
    row = await cursor.fetchone()
    if not row:
        raise HTTPException(404, "organization_not_found")
    candidate, source = request.candidate_url, request.source_url
    if request.method == "OSM":
        tags = row["tags"]
        candidate = next(
            (
                tags.get(key)
                for key in ("website", "contact:website", "url")
                if tags.get(key)
            ),
            None,
        )
        source = f"https://www.openstreetmap.org/{row['osm_type']}/{row['osm_id']}"
        if candidate:
            candidate = candidate.split(";")[0].strip()
            if "://" not in candidate:
                candidate = "https://" + candidate
    if request.method == "PUBLIC_SEARCH" and candidate and not source:
        raise HTTPException(422, "source_url_required")
    try:
        if source:
            source = str(parse_url(source))
        if candidate:
            candidate = str(parse_url(candidate))
    except UnsafeURL as error:
        raise HTTPException(422, f"url_rejected:{error}") from None
    cursor = await connection.execute(
        """
        SELECT pg_try_advisory_lock(hashtextextended(%s, 9918)) AS locked
    """,
        (str(business_id),),
    )
    if not (await cursor.fetchone())["locked"]:
        raise HTTPException(409, "website_check_in_progress")
    cursor = await connection.execute(
        """
        SELECT * FROM lead_lipetsk_website_checks
        WHERE business_id=%s AND method=%s AND candidate_url IS NOT DISTINCT FROM %s
          AND source_url IS NOT DISTINCT FROM %s AND checked_at > now() - interval '20 minutes'
        ORDER BY checked_at DESC LIMIT 1
    """,
        (business_id, request.method, candidate, source),
    )
    existing = await cursor.fetchone()
    if existing:
        return existing
    result = (
        await inspect_candidate(candidate, row["name"], row["address"])
        if candidate
        else no_candidate(
            "osm_has_no_website_tag"
            if request.method == "OSM"
            else "no_candidate_supplied"
        )
    )
    return await save_observation(
        connection, business_id, request.method, source, result
    )


@router.get("/{business_id}/website-checks")
async def history(business_id: UUID):
    async with await connect() as connection:
        return {"items": await recent_checks(connection, business_id)}


@router.post("/{business_id}/website-checks")
async def check(business_id: UUID, request: ObservationRequest):
    async with await connect() as connection:
        return await observe(connection, business_id, request)
