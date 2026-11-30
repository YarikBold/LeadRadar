import math
import re
from collections import defaultdict
from uuid import NAMESPACE_URL, uuid5

from app.osm.overpass import TAXONOMY

WEBSITE_TAGS = ("website", "contact:website", "url")
PHONE_TAGS = ("phone", "contact:phone")
ADDRESS_TAGS = (
    "addr:full",
    "addr:street",
    "addr:place",
    "addr:housenumber",
    "addr:unit",
)
INACTIVE = {
    "no",
    "vacant",
    "closed",
    "disused",
    "abandoned",
    "construction",
    "proposed",
}
NON_BUSINESS = {
    "amenity": {
        "bench",
        "waste_basket",
        "waste_disposal",
        "recycling",
        "toilets",
        "shelter",
        "drinking_water",
        "fountain",
        "clock",
        "parking_entrance",
        "bicycle_parking",
        "place_of_worship",
        "grave_yard",
        "hunting_stand",
        "post_box",
        "public_bookcase",
        "police",
        "fire_station",
        "townhall",
        "prison",
        "courthouse",
    },
    "leisure": {"park", "playground", "pitch", "dog_park", "nature_reserve", "garden"},
    "tourism": {"artwork", "viewpoint", "information", "picnic_site"},
}
STORED_TAGS = (
    set(TAXONOMY)
    | set(WEBSITE_TAGS)
    | set(ADDRESS_TAGS)
    | {
        "name",
        "name:ru",
        "brand",
        "opening_hours",
        "rating",
    }
)


def normalized(value: str) -> str:
    return " ".join(re.findall(r"\w+", value.casefold().replace("ё", "е")))


def phone_numbers(tags: dict) -> set[str]:
    numbers = set()
    for key in PHONE_TAGS:
        for number in tags.get(key, "").split(";"):
            digits = re.sub(r"\D", "", number)
            if len(digits) == 11 and digits.startswith("8"):
                digits = "7" + digits[1:]
            if len(digits) >= 10:
                numbers.add(digits)
    return numbers


def transform(element: dict) -> dict | None:
    tag_data = element.get("tags")
    osm_id = element.get("id")
    osm_type = element["type"]
    point = element if osm_type == "node" else element.get("center")
    if not isinstance(tag_data, dict) or type(osm_id) is not int or osm_id <= 0:
        return None
    if not isinstance(point, dict):
        return None
    lon, lat = point.get("lon"), point.get("lat")
    if (
        type(lon) not in (int, float)
        or type(lat) not in (int, float)
        or not (-180 <= lon <= 180 and -90 <= lat <= 90)
    ):
        return None
    tags = {
        k: v.strip() for k, v in tag_data.items() if isinstance(v, str) and v.strip()
    }
    name = tags.get("name:ru") or tags.get("name")
    if not name or any(
        tags.get(key) == "yes" for key in ("disused", "abandoned", "demolished")
    ):
        return None
    categories = [
        f"{key}={value}"
        for key in TAXONOMY
        for value in tags.get(key, "").split(";")
        if value and value not in INACTIVE and value not in NON_BUSINESS.get(key, ())
    ]
    if not categories:
        return None
    address = (
        tags.get("addr:full")
        or ", ".join(
            value
            for value in (
                tags.get("addr:street") or tags.get("addr:place"),
                tags.get("addr:housenumber"),
                tags.get("addr:unit"),
            )
            if value
        )
        or None
    )
    try:
        rating = float(tags.get("rating", ""))
        if not 0 <= rating <= 5:
            rating = None
    except ValueError:
        rating = None
    return {
        "id": str(
            uuid5(NAMESPACE_URL, f"https://www.openstreetmap.org/{osm_type}/{osm_id}")
        ),
        "osm_type": osm_type,
        "osm_id": osm_id,
        "name": name,
        "lon": lon,
        "lat": lat,
        "category": categories[0],
        "categories": categories,
        "tags": {key: value for key, value in tags.items() if key in STORED_TAGS},
        "website_status": "TAGGED_IN_OSM"
        if set(tags).intersection(WEBSITE_TAGS)
        else "NOT_TAGGED_IN_OSM",
        "has_phone": bool(set(tags).intersection(PHONE_TAGS)),
        "phones": sorted(phone_numbers(tags)),
        "address": address,
        "rating": rating,
    }


def same_place(a: dict, b: dict) -> bool:
    if a["osm_type"] == b["osm_type"] or not set(a["categories"]).intersection(
        b["categories"]
    ):
        return False
    dx = math.radians(a["lon"] - b["lon"]) * math.cos(math.radians(a["lat"]))
    dy = math.radians(a["lat"] - b["lat"])
    if math.hypot(dx, dy) * 6_371_000 > 25:
        return False
    if (
        a["address"]
        and b["address"]
        and normalized(a["address"]) != normalized(b["address"])
    ):
        return False
    if a["phones"] and b["phones"] and not set(a["phones"]).intersection(b["phones"]):
        return False
    shared_phone = set(a["phones"]).intersection(b["phones"])
    shared_address = (
        a["address"]
        and b["address"]
        and any(a["tags"].get(key) for key in ("addr:housenumber", "addr:full"))
        and any(b["tags"].get(key) for key in ("addr:housenumber", "addr:full"))
    )
    return bool(shared_phone or shared_address)


def deduplicate(records: list[dict]) -> list[dict]:
    unique = {(row["osm_type"], row["osm_id"]): row for row in records}
    by_name = defaultdict(list)
    for row in unique.values():
        by_name[normalized(row["name"])].append(row)
    for matches in by_name.values():
        groups: list[list[dict]] = []
        for row in sorted(
            matches,
            key=lambda item: (
                item["website_status"] == "NOT_TAGGED_IN_OSM",
                item["osm_type"],
                item["osm_id"],
            ),
        ):
            eligible = [
                group
                for group in groups
                if all(same_place(row, member) for member in group)
            ]
            if len(eligible) == 1:
                eligible[0].append(row)
            else:
                groups.append([row])
        for representative, *duplicates in groups:
            members = [representative, *duplicates]
            for member in members:
                member["canonical_id"] = representative["id"]
                member.pop("phones")
            representative["categories"] = list(
                dict.fromkeys(
                    category for member in members for category in member["categories"]
                )
            )
            representative["has_phone"] = any(member["has_phone"] for member in members)
            representative["address"] = next(
                (member["address"] for member in members if member["address"]), None
            )
            representative["rating"] = next(
                (
                    member["rating"]
                    for member in members
                    if member["rating"] is not None
                ),
                None,
            )
    return list(unique.values())
