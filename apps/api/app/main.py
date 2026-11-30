import asyncio
import logging
import os
from collections.abc import Awaitable, Callable

import psycopg
from fastapi import FastAPI, Response
from redis import asyncio as redis
from redis.exceptions import RedisError

from app.database import connect
from app.leads.routes import router as leads_router
from app.osm.routes import router as lipetsk_router
from app.website.routes import router as website_router

logger = logging.getLogger(__name__)
app = FastAPI(title="LeadRadar RU", version="0.2.0")
app.include_router(lipetsk_router)
app.include_router(leads_router)
app.include_router(website_router)


async def check_postgis() -> None:
    async with await connect() as connection:
        await connection.execute("SELECT postgis_version()")


async def check_redis() -> None:
    async with redis.Redis.from_url(
        os.getenv("REDIS_URL", "redis://redis:6379/0"),
        socket_connect_timeout=2,
        socket_timeout=2,
    ) as client:
        if not await client.ping():
            raise RedisError("Redis did not acknowledge PING")


async def probe(name: str, check: Callable[[], Awaitable[None]]) -> str:
    try:
        async with asyncio.timeout(3):
            await check()
    except (psycopg.Error, RedisError, OSError, ValueError):
        logger.warning("%s readiness probe failed", name)
        return "unavailable"
    return "ok"


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready")
async def ready(response: Response) -> dict:
    postgis, redis_status = await asyncio.gather(
        probe("PostGIS", check_postgis),
        probe("Redis", check_redis),
    )
    checks = {"postgis": postgis, "redis": redis_status}
    is_ready = all(status == "ok" for status in checks.values())
    if not is_ready:
        response.status_code = 503
    return {"status": "ready" if is_ready else "not_ready", "checks": checks}
