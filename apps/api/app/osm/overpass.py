import asyncio
import json
import os
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

import httpx

PRIMARY = "https://maps.mail.ru/osm/tools/overpass/api/interpreter"
BACKUP = "https://overpass.private.coffee/api/interpreter"
BOUNDARY = json.loads(
    Path(__file__).with_name("lipetsk.geojson").read_text(encoding="utf-8")
)
CITY, *DISTRICTS = BOUNDARY["features"]
CITY_ID = CITY["properties"]["osm_relation_id"]
TAXONOMY = (
    "shop",
    "craft",
    "office",
    "healthcare",
    "amenity",
    "leisure",
    "tourism",
    "industrial",
    "club",
)
MAX_RESPONSE = 32 * 1024 * 1024


class OverpassError(Exception):
    def __init__(self, code: str, retry_after: int = 0):
        super().__init__(code)
        self.code = code
        self.retry_after = retry_after


def city_query(at: datetime | None = None) -> str:
    # City bounds help the server narrow its scan, while area and PostGIS limit the results.
    west, south, east, north = BOUNDARY["bbox"]
    bounds = f"{south},{west},{north},{east}"
    keys = "|".join(TAXONOMY)
    selectors = "".join(
        f'nwr["{name}"][~"^({keys})$"~"."](area.city)({bounds});'
        for name in ("name", "name:ru")
    )
    date_setting = (
        f'[date:"{at.astimezone(UTC).isoformat().replace("+00:00", "Z")}"]'
        if at
        else ""
    )
    return (
        f"[out:json][timeout:50][maxsize:67108864]{date_setting};"
        f"rel({CITY_ID});map_to_area->.city;"
        f"({selectors});out center;out count;"
    )


def retry_seconds(header: str | None) -> int:
    if header:
        try:
            return max(0, int(header))
        except ValueError:
            try:
                date = parsedate_to_datetime(header)
                return max(0, int((date - datetime.now(UTC)).total_seconds()) + 1)
            except (TypeError, ValueError):
                pass
    return 900


def parse_result(raw: bytearray) -> tuple[list[dict], datetime]:
    try:
        data = json.loads(raw)
        elements = data["elements"]
        timestamp = datetime.fromisoformat(data["osm3s"]["timestamp_osm_base"])
        marker = elements[-1]
        records = elements[:-1]
        if (
            data.get("remark")
            or marker["type"] != "count"
            or int(marker["tags"]["total"]) != len(records)
            or any(
                record.get("type") not in {"node", "way", "relation"}
                for record in records
            )
            or timestamp.tzinfo is None
        ):
            raise ValueError("Incomplete result")
    except (ValueError, TypeError, KeyError, IndexError, AttributeError) as error:
        raise OverpassError("invalid_or_partial_response") from error
    if not records:
        raise OverpassError("empty_overpass_result")
    return records, timestamp


async def request_city(
    client: httpx.AsyncClient,
    endpoint: str,
    *,
    at: datetime | None = None,
    query: str | None = None,
) -> tuple[list[dict], datetime]:
    try:
        async with asyncio.timeout(68):
            async with client.stream(
                "GET",
                endpoint,
                params={"data": query if query is not None else city_query(at)},
            ) as response:
                if response.status_code == 429:
                    raise OverpassError(
                        "overpass_rate_limited",
                        retry_seconds(response.headers.get("Retry-After")),
                    )
                if not response.is_success:
                    raise OverpassError(f"overpass_http_{response.status_code}")
                result = bytearray()
                async for chunk in response.aiter_bytes():
                    result.extend(chunk)
                    if len(result) > MAX_RESPONSE:
                        raise OverpassError("overpass_response_too_large")
        return parse_result(result)
    except (TimeoutError, httpx.TimeoutException) as error:
        raise OverpassError("overpass_timeout") from error
    except httpx.RequestError as error:
        raise OverpassError("overpass_connection_error") from error


async def fetch_city(client: httpx.AsyncClient) -> tuple[list[dict], datetime, str]:
    # The reserve is intentionally skipped after 429 or a client-side timeout.
    # A timed-out client cannot determine whether the upstream is still executing.
    try:
        records, timestamp = await request_city(client, PRIMARY)
        return records, timestamp, "vk_maps"
    except OverpassError as error:
        reserve = os.getenv("OVERPASS_BACKUP_URL", BACKUP)
        if (
            not reserve
            or reserve == PRIMARY
            or error.code
            not in {
                "overpass_http_502",
                "overpass_http_503",
                "overpass_http_504",
                "overpass_connection_error",
            }
        ):
            raise
    records, timestamp = await request_city(client, reserve)
    return records, timestamp, "backup"
