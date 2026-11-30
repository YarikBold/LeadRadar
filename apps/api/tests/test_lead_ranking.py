import csv
from io import BytesIO, StringIO

import pytest
from app.leads.collect_phones import approved_phone, inspect_phone_tags
from app.leads.engine import (
    DEFAULT_WEIGHTS,
    BusinessQualificationEngine,
    assess,
    configured_weights,
    score_band,
)
from app.leads.export import export_bytes
from app.leads.ranking import ordered
from openpyxl import load_workbook


@pytest.mark.parametrize(
    ("category", "tags", "kind"),
    [
        ("amenity=atm", {}, "NON_COMMERCIAL"),
        ("leisure=park", {}, "NON_COMMERCIAL"),
        ("office=government", {}, "PUBLIC_INSTITUTION"),
        ("shop=florist", {}, "COMMERCIAL"),
        ("craft=metal_construction", {}, "COMMERCIAL"),
        ("amenity=clinic", {}, "UNCERTAIN"),
        ("amenity=clinic", {"operator:type": "private"}, "COMMERCIAL"),
        ("amenity=school", {"ownership": "private"}, "COMMERCIAL"),
        ("amenity=clinic", {"ownership": "municipal"}, "PUBLIC_INSTITUTION"),
        ("shop=yes", {}, "UNCERTAIN"),
        ("shop=books", {"historic": "monument"}, "NON_COMMERCIAL"),
    ],
)
def test_business_rules(category, tags, kind):
    assert BusinessQualificationEngine.classify([category], tags)[0] == kind


def test_scoring_explained_and_weights_configurable(monkeypatch):
    row = {
        "tags": {
            "opening_hours": "10:00-17:00",
            "brand": "Синтетическая сеть",
            "business_contact_available": "yes",
            "operator:type": "private",
        },
        "category": "shop=car_repair",
        "categories": ["shop=car_repair"],
        "empty_name": False,
        "suspicious_name": False,
        "category_review": None,
        "invalid_coordinates": False,
        "rating": 0,
        "listed_business_phone": True,
        "website_status": "NOT_TAGGED_IN_OSM",
        "has_phone": True,
        "complete_address": True,
    }
    assert assess(row, DEFAULT_WEIGHTS)[1] == 100
    assert assess(row, DEFAULT_WEIGHTS)[2]["additional_contact"]["points"] == 0
    row.update(
        tags={},
        has_phone=True,
        complete_address=True,
        listed_business_phone=False,
        rating=None,
    )
    _, score, breakdown, _ = assess(row, DEFAULT_WEIGHTS)
    assert score == sum(value["points"] for value in breakdown.values())
    assert score < 65
    assert breakdown["phone"]["points"] == breakdown["address"]["points"] == 0
    assert (
        breakdown["freshness"]["points"]
        == breakdown["additional_contact"]["points"]
        == 0
    )
    assert breakdown["website"]["points"] == breakdown["commercial"]["points"] == 0
    assert [score_band(n) for n in (44, 45, 64, 65, 79, 80)] == [
        "LOW",
        "MEDIUM",
        "MEDIUM",
        "PROMISING",
        "PROMISING",
        "VERY_PROMISING",
    ]
    monkeypatch.setenv("LEAD_SCORE_WEIGHTS", '{"phone":30,"category_priority":45}')
    assert configured_weights()["phone"] == 30
    monkeypatch.setenv("LEAD_SCORE_WEIGHTS", '{"phone":"25"}')
    with pytest.raises(ValueError):
        configured_weights()


def test_sorting_cannot_change_membership_of_top_hundred():
    rows = [{"score": score, "name": str(score)} for score in reversed(range(101))]
    ascending = ordered(rows, "score_asc", 100)
    assert len(ascending) == 100
    assert ascending[0]["score"] == 1
    assert ascending[-1]["rank"] == 1


@pytest.mark.parametrize(
    ("tags", "expected"),
    [
        ({}, "NO_TAG"),
        ({"phone": ""}, "INVALID_FORMAT"),
        ({"contact:phone": "уточнить"}, "INVALID_FORMAT"),
        ({"phone": "+79000000000"}, "MOBILE_RESTRICTED"),
        ({"contact:mobile": "+78000000000"}, "MOBILE_RESTRICTED"),
        ({"contact:phone": "+78000000000"}, "APPROVED_FIXED"),
    ],
)
def test_phone_audit_keeps_only_keys_and_outcome(tags, expected):
    keys, outcome = inspect_phone_tags(tags)
    assert list(keys) == list(tags)
    assert all(type(value) is bool for value in keys.values())
    assert outcome == expected


def test_phone_policy_and_safe_exports():
    assert approved_phone({"phone": "+7 (900) 000-00-00"}) is None
    assert approved_phone({"phone": "8 (800) 000-00-00"}) == "+78000000000"
    sample = {
        "name": "=пример",
        "phone": "+78000000000",
        "notes": "private",
        "source_url": "https://www.openstreetmap.org/node/1",
        "score": 90,
    }
    csv_data, _ = export_bytes([sample], "csv")
    rows = list(csv.DictReader(StringIO(csv_data.decode("utf-8-sig"))))
    assert rows[0]["Организация"] == "'=пример"
    assert rows[0]["Телефон"] == "'+78000000000"
    assert rows[0]["Дата формирования UTC"]
    assert "private" not in csv_data.decode()
    data, _ = export_bytes([sample], "xlsx")
    book = load_workbook(BytesIO(data), read_only=True)
    records = list(book["Лиды"].rows)
    assert records[1][0].value == "=пример" and records[1][0].data_type == "s"
    assert records[1][4].value == "+78000000000"
    assert "OpenStreetMap" in book["Источник"]["B2"].value
