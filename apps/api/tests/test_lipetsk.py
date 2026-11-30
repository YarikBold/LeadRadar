import json
from datetime import UTC, datetime

import httpx
import pytest
from app.osm.normalize import deduplicate, transform
from app.osm.overpass import (
    BOUNDARY,
    CITY_ID,
    PRIMARY,
    OverpassError,
    city_query,
    fetch_city,
)
from app.osm.phone_quality import phone_quality

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


def object_at(osm_type="node", osm_id=1, **tags):
    point = {"lat": 52.6088, "lon": 39.5978}
    coords = point if osm_type == "node" else {"center": point}
    return {
        "type": osm_type,
        "id": osm_id,
        **coords,
        "tags": {"name": "Синтетическая мастерская", "craft": "shoemaker", **tags},
    }


def response(elements):
    return {
        "osm3s": {"timestamp_osm_base": "2026-11-30T10:00:00Z"},
        "elements": [
            *elements,
            {"type": "count", "tags": {"total": str(len(elements))}},
        ],
    }


def test_query_uses_the_administrative_boundary_and_all_element_types():
    query = city_query()
    assert CITY_ID == 1273067
    assert f"rel({CITY_ID});map_to_area" in query
    assert 'nwr["name"]' in query and 'nwr["name:ru"]' in query
    assert "out center;out count;" in query
    assert len(BOUNDARY["features"]) == 5
    archived = city_query(datetime(2026, 11, 30, 7, 52, 5, tzinfo=UTC))
    assert '[date:"2026-11-30T07:52:05Z"]' in archived
    assert "[date:" not in query


def test_normalization_tracks_source_signals_and_supported_types():
    for osm_type in ("node", "way", "relation"):
        missing = transform(object_at(osm_type, website=" "))
        assert missing["website_status"] == "NOT_TAGGED_IN_OSM"
        assert missing["osm_type"] == osm_type
    for key in ("website", "contact:website", "url"):
        listed = transform(object_at(**{key: "https://example.invalid"}))
        assert listed["website_status"] == "TAGGED_IN_OSM"
    public = transform(object_at(phone="+70000000000", rating="4.2"))
    assert public["has_phone"] and public["rating"] == 4.2
    assert "phone" not in public["tags"]
    assert transform(object_at(craft="vacant", amenity="bench")) is None


@pytest.mark.parametrize("key", ["phone", "contact:phone", "mobile", "contact:mobile"])
def test_phone_key_presence_only_is_stored(key):
    row = transform(object_at(**{key: "пример"}))
    assert row["has_phone"] is True
    assert row["tags"]["phone_tag_keys"] == [key]
    assert key not in row["tags"]
    assert row["phones"] == []


def test_dedup_preserves_all_different_osm_ids_even_with_shared_phone():
    result = deduplicate(
        [
            transform(object_at(phone="+70000000000")),
            transform(object_at(phone="+70000000000")),
            transform(
                object_at("way", 1, phone="80000000000", url="https://example.invalid")
            ),
            transform(
                object_at("relation", 1, phone="+71111111111", **{"addr:unit": "12"})
            ),
        ]
    )
    assert len(result) == 3
    canonical = [item for item in result if item["id"] == item["canonical_id"]]
    assert len(canonical) == 3
    assert all("phones" not in item for item in canonical)
    assert (
        next(item for item in canonical if item["osm_type"] == "way")["website_status"]
        == "TAGGED_IN_OSM"
    )


@pytest.mark.parametrize("status", [502, 504])
async def test_fallback_is_sequential_and_only_on_transient_server_failure(
    monkeypatch, status
):
    reserve = "https://reserve.example.invalid/interpreter"
    monkeypatch.setenv("OVERPASS_BACKUP_URL", reserve)
    calls = []

    async def handler(request):
        endpoint = str(request.url.copy_with(query=None))
        calls.append(endpoint)
        if endpoint == PRIMARY:
            return httpx.Response(status)
        return httpx.Response(200, json=response([object_at()]))

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        records, timestamp, provider = await fetch_city(client)
    assert calls == [PRIMARY, reserve]
    assert records == [object_at()]
    assert timestamp == datetime(2026, 11, 30, 10, tzinfo=UTC)
    assert provider == "backup"


async def test_rate_limit_respects_retry_after_and_never_uses_reserve():
    calls = []

    def handler(request):
        calls.append(request.url.host)
        return httpx.Response(429, headers={"Retry-After": "1200"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(OverpassError) as failure:
            await fetch_city(client)
    assert calls == ["maps.mail.ru"]
    assert failure.value.code == "overpass_rate_limited"
    assert failure.value.retry_after == 1200


async def test_partial_result_is_not_a_snapshot():
    payload = response([object_at()])
    payload["remark"] = "runtime error"
    transport = httpx.MockTransport(
        lambda _: httpx.Response(200, content=json.dumps(payload))
    )
    async with httpx.AsyncClient(transport=transport) as client:
        with pytest.raises(OverpassError, match="invalid_or_partial_response"):
            await fetch_city(client)


def test_phone_audit_counts_distinct_organizations_and_phone_formats():
    first = transform(object_at(phone="+7 (000) 000-00-00"))
    duplicate = transform(object_at("way", phone="8 (000) 000-00-00"))
    second = transform(object_at(osm_id=2, phone="80000000000; +71111111111"))
    invalid = transform(object_at(osm_id=3, phone="уточнить на месте"))
    rows = [first, duplicate, second, invalid]
    canonical_ids = {row["id"]: row["id"] for row in rows}
    canonical_ids[duplicate["id"]] = first["id"]
    assert phone_quality(rows, canonical_ids) == {
        "with_phone_tag": 3,
        "with_normalized_phone": 2,
        "without_normalized_phone": 1,
        "repeated_numbers": 1,
        "organizations_with_repeated_phone": 2,
    }
    assert not phone_quality([], {})["repeated_numbers"]
