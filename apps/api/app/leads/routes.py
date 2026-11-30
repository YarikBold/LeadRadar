from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response
from starlette.concurrency import run_in_threadpool

from app.database import connect
from app.leads import crm, ranking, verification
from app.leads.export import export_bytes
from app.leads.schemas import (
    CRMUpdate,
    DomainDecision,
    QualificationDecision,
    RankFilters,
    WebsiteReview,
)
from app.osm.repository import ATTRIBUTION

router = APIRouter(prefix="/api/v1/lipetsk", tags=["Lead ranking"])
Filters = Annotated[RankFilters, Query()]


@router.get("/top")
async def top(filters: Filters):
    async with await connect() as connection, connection.transaction():
        snapshot, key = await ranking.rank_context(connection)
        rows = await ranking.ranked(connection, snapshot, key, filters)
    overall = ranking.metrics(rows)
    return {
        "items": ranking.ordered(rows, filters.sort, 100),
        "metrics": overall,
        "facets": {
            "categories": sorted(
                {category for row in rows for category in row["categories"]}
            ),
            "districts": sorted({row["district"] for row in rows if row["district"]}),
        },
        "attribution": ATTRIBUTION,
    }


@router.get("/top/audit")
async def audit():
    async with await connect() as connection, connection.transaction():
        snapshot, key = await ranking.rank_context(connection)
        return await ranking.audit(connection, snapshot, key)


@router.get("/top/export")
async def export(
    filters: Filters,
    format: Literal["csv", "xlsx"] = "xlsx",
    scope: Literal["top", "eligible", "categories", "phones"] = "top",
):
    if scope == "categories" and not filters.category:
        raise HTTPException(422, "choose_at_least_one_category")
    async with await connect() as connection, connection.transaction():
        snapshot, key = await ranking.rank_context(connection)
        rows = await ranking.ranked(connection, snapshot, key, filters, scope=scope)
    payload, generated_at = await run_in_threadpool(
        export_bytes,
        ranking.ordered(rows, filters.sort, 100 if scope == "top" else None),
        format,
    )
    media_type = (
        "text/csv"
        if format == "csv"
        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    return Response(
        payload,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="leadradar-lipetsk-{scope}.{format}"',
            "Cache-Control": "no-store",
            "X-Generated-At": generated_at.isoformat(),
            "X-Data-Source": "OpenStreetMap; ODbL 1.0",
        },
    )


@router.get("/organizations/{business_id}")
async def organization(business_id: UUID):
    async with await connect() as connection, connection.transaction():
        snapshot, key = await ranking.rank_context(connection)
        business = await ranking.business_detail(connection, snapshot, key, business_id)
        lead = await crm.crm_detail(connection, business_id)
        if not business and not lead:
            raise HTTPException(404, "organization_not_found")
        history = await verification.history(connection, business_id)
    return {
        "business": business,
        "crm": lead,
        "history": history,
        "attribution": ATTRIBUTION,
    }


@router.get("/crm")
async def list_crm():
    async with await connect() as connection:
        return {"items": await crm.list_crm(connection)}


@router.put("/crm/{business_id}")
async def edit_crm(business_id: UUID, update: CRMUpdate):
    async with await connect() as connection:
        lead = await crm.update_crm(connection, business_id, update)
    if lead is None:
        raise HTTPException(404, "organization_not_found")
    return lead


@router.post("/crm/{business_id}/website-checks")
async def add_website_check(business_id: UUID, review: WebsiteReview):
    async with await connect() as connection:
        lead = await crm.record_review(connection, business_id, review)
    if lead is None:
        raise HTTPException(404, "organization_not_found")
    return lead


@router.get("/top/qualification")
async def qualification_review(
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0, le=100000)] = 0,
):
    async with await connect() as connection, connection.transaction():
        snapshot, key = await ranking.rank_context(connection)
        if not snapshot:
            return {"items": [], "total": 0}
        cursor = await connection.execute(
            """
            SELECT b.id AS business_id, b.name, b.category, b.district,
                   q.score_breakdown->'commercial'->>'reason' AS reason,
                   count(*) OVER () AS total
            FROM lead_lipetsk_qualifications q JOIN osm_lipetsk_objects b ON b.id=q.business_id
            WHERE q.qualification_type='UNCERTAIN' AND q.snapshot_at=%s AND q.scoring_key=%s
            ORDER BY b.name, b.osm_type, b.osm_id LIMIT %s OFFSET %s
        """,
            (snapshot["refreshed_at"], key, limit, offset),
        )
        rows = await cursor.fetchall()
    return {"items": rows, "total": rows[0]["total"] if rows else 0}


@router.get("/top/queues/{section}")
async def queue(
    section: Literal["chain", "domains", "manual", "excluded"],
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0, le=100000)] = 0,
):
    async with await connect() as connection, connection.transaction():
        snapshot, key = await ranking.rank_context(connection)
        return await ranking.queue(connection, snapshot, key, section, limit, offset)


@router.post("/organizations/{business_id}/qualification")
async def qualify(business_id: UUID, review: QualificationDecision):
    async with await connect() as connection:
        return await verification.record_decision(
            connection, business_id, "QUALIFICATION", review
        )


@router.post("/organizations/{business_id}/domain-review")
async def review_domain(business_id: UUID, review: DomainDecision):
    async with await connect() as connection:
        return await verification.record_decision(
            connection, business_id, "WEBSITE", review
        )
