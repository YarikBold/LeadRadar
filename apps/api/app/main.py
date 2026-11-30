import asyncio
import logging
import os
from collections.abc import Awaitable, Callable

import psycopg
from fastapi import FastAPI, Response
from redis import asyncio as redis
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)
app = FastAPI(title="LeadRadar RU", version="0.1.0")


async def check_postgis() -> None:
    connection = await psycopg.AsyncConnection.connect(
        host=os.getenv("POSTGRES_HOST", "db"),
        dbname=os.getenv("POSTGRES_DB", "leadradar"),
        user=os.getenv("POSTGRES_USER", "leadradar"),
        password=os.getenv("POSTGRES_PASSWORD", ""),
        connect_timeout=2,
    )
    async with connection:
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
