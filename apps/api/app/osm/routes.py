import math
import os
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.database import connect
from app.osm import repository
from app.osm.normalize import deduplicate, transform
from app.osm.overpass import BOUNDARY, CITY_ID, OverpassError, fetch_city

router = APIRouter(prefix="/api/v1/lipetsk", tags=["Lipetsk"])
WebsiteStatus = Literal["NOT_TAGGED_IN_OSM", "TAGGED_IN_OSM"]
CACHE_TTL = timedelta(hours=24)
REFRESH_LOCK = 880014650


class Filters(BaseModel):
    category: str | None = Field(default=None, max_length=250)
    district: str | None = Field(default=None, max_length=100)
    website_status: WebsiteStatus | None = None
    has_phone: bool = False
    has_address: bool = False
    has_rating: bool = False


class RefreshRequest(BaseModel):
    city: Literal["lipetsk"]


@router.get("/boundary")
async def boundary():
    return BOUNDARY


@router.get("/summary")
async def summary():
    async with await connect() as connection:
        return await repository.summary(connection)


@router.get("/businesses")
async def businesses(
    filters: Annotated[Filters, Query()],
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0, le=100000)] = 0,
):
    async with await connect() as connection:
        return await repository.businesses(connection, filters, limit, offset)


@router.get("/map")
async def business_map(filters: Annotated[Filters, Query()]):
    async with await connect() as connection:
        return await repository.map_features(connection, filters)


async def pause_refresh(connection, delay, error):
    await connection.execute(
        "UPDATE osm_lipetsk_snapshot SET next_attempt_at=%s, last_error=%s WHERE relation_id=%s",
        (datetime.now(UTC) + timedelta(seconds=delay), error, CITY_ID),
    )


@router.post("/refresh")
async def refresh(request: RefreshRequest):
    async with await connect() as connection:
        cursor = await connection.execute(
            "SELECT pg_try_advisory_lock(%s) AS locked", (REFRESH_LOCK,)
        )
        if not (await cursor.fetchone())["locked"]:
            raise HTTPException(
                409, "refresh_in_progress", headers={"Retry-After": "15"}
            )
        await connection.execute(
            "INSERT INTO osm_lipetsk_snapshot (relation_id) VALUES (%s) ON CONFLICT DO NOTHING",
            (CITY_ID,),
        )
        state = await repository.snapshot_state(connection)
        now = datetime.now(UTC)
        if state["refreshed_at"] and now < state["refreshed_at"] + CACHE_TTL:
            return {"result": "cached", **await repository.summary(connection)}
        remaining = math.ceil((state["next_attempt_at"] - now).total_seconds())
        if remaining > 0:
            raise HTTPException(
                429,
                state["last_error"] or "refresh_cooldown",
                headers={"Retry-After": str(remaining)},
            )

        # Preserve a cooldown even if the process exits mid-request.
        await pause_refresh(connection, 300, None)
        try:
            async with httpx.AsyncClient(
                headers={
                    "User-Agent": "LeadRadar-RU/1.0 (+https://github.com/YarikBold/LeadRadar)",
                    "Accept": "application/json",
                },
                timeout=httpx.Timeout(60.0, connect=8.0),
                verify=os.getenv("OVERPASS_CA_BUNDLE") or True,
            ) as client:
                elements, timestamp, provider = await fetch_city(client)
            if state["osm_timestamp"] and timestamp < state["osm_timestamp"]:
                raise OverpassError("older_overpass_snapshot")
            records = [item for element in elements if (item := transform(element))]
            accepted = await repository.spatially_filter(connection, records)
            if not accepted:
                raise OverpassError("empty_lipetsk_snapshot")
        except OverpassError as error:
            delay = max(error.retry_after, 300)
            await pause_refresh(connection, delay, error.code)
            raise HTTPException(
                429 if error.code == "overpass_rate_limited" else 503,
                error.code,
                headers={"Retry-After": str(delay)},
            ) from error

        now = datetime.now(UTC)
        await repository.replace_snapshot(
            connection,
            deduplicate(accepted),
            now,
            timestamp,
            provider,
            len(elements),
            now + CACHE_TTL,
        )
        return {"result": "updated", **await repository.summary(connection)}
