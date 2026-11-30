import json
import os

DEFAULT_WEIGHTS = {
    "phone": 35,
    "address": 0,
    "commercial": 0,
    "website": 0,
    "completeness": 25,
    "additional_contact": 0,
    "category_priority": 40,
    "freshness": 0,
}
ZERO_WEIGHT = ("address", "commercial", "website", "freshness", "additional_contact")

PUBLIC = {
    "office=government",
    "amenity=townhall",
    "amenity=police",
    "amenity=fire_station",
    "amenity=courthouse",
    "amenity=prison",
    "office=diplomatic",
}
NON_COMMERCIAL = {
    "amenity=atm",
    "amenity=bench",
    "amenity=toilets",
    "amenity=bus_station",
    "amenity=shelter",
    "amenity=drinking_water",
    "amenity=community_centre",
    "amenity=library",
    "amenity=place_of_worship",
    "amenity=grave_yard",
    "amenity=playground",
    "leisure=park",
    "leisure=garden",
    "leisure=playground",
    "leisure=pitch",
    "leisure=dog_park",
    "leisure=nature_reserve",
    "tourism=artwork",
    "tourism=viewpoint",
    "tourism=information",
    "historic=memorial",
    "historic=monument",
    "highway=bus_stop",
    "public_transport=platform",
}
OWNERSHIP_SENSITIVE = {
    "amenity=school",
    "amenity=kindergarten",
    "amenity=university",
    "amenity=college",
    "amenity=language_school",
    "amenity=training",
    "amenity=clinic",
    "amenity=hospital",
    "amenity=doctors",
    "amenity=social_facility",
    "amenity=post_office",
    "healthcare=hospital",
    "healthcare=clinic",
    "healthcare=doctor",
    "leisure=sports_centre",
    "leisure=swimming_pool",
}
COMMERCIAL = {
    "amenity=cafe",
    "amenity=restaurant",
    "amenity=bar",
    "amenity=pub",
    "amenity=fast_food",
    "amenity=food_court",
    "amenity=fuel",
    "amenity=car_wash",
    "amenity=car_rental",
    "amenity=bank",
    "amenity=bureau_de_change",
    "amenity=pharmacy",
    "amenity=dentist",
    "amenity=veterinary",
    "amenity=marketplace",
    "amenity=driving_school",
    "amenity=cinema",
    "amenity=nightclub",
    "amenity=ice_cream",
    "healthcare=pharmacy",
    "healthcare=dentist",
    "healthcare=laboratory",
    "healthcare=optometrist",
    "healthcare=physiotherapist",
    "office=company",
    "office=estate_agent",
    "office=lawyer",
    "office=insurance",
    "office=accountant",
    "office=architect",
    "office=financial",
    "office=telecommunication",
    "office=it",
    "office=travel_agent",
    "office=advertising_agency",
    "office=tax_advisor",
    "office=employment_agency",
    "office=logistics",
    "office=construction_company",
    "leisure=fitness_centre",
    "leisure=bowling_alley",
    "leisure=amusement_arcade",
    "tourism=hotel",
    "tourism=guest_house",
    "tourism=apartment",
    "tourism=hostel",
    "tourism=motel",
    "tourism=chalet",
}
SPECIFIC_SECTORS = {"shop", "craft", "industrial"}
GENERIC = {
    "yes",
    "other",
    "unknown",
    "fixme",
    "no",
    "vacant",
    "closed",
    "construction",
    "disused",
}
HIGH_PRIORITY = {
    "amenity=cafe",
    "amenity=restaurant",
    "amenity=clinic",
    "amenity=dentist",
    "healthcare=clinic",
    "healthcare=dentist",
    "shop=car_repair",
    "shop=beauty",
    "shop=hairdresser",
    "shop=florist",
    "shop=furniture",
    "shop=doors",
    "shop=optician",
    "shop=car_parts",
    "office=construction_company",
    "office=company",
    "office=estate_agent",
    "leisure=fitness_centre",
    "tourism=hotel",
    "tourism=guest_house",
}


class BusinessQualificationEngine:
    @staticmethod
    def classify(categories, tags):
        labels = set(categories)
        labels.update(
            f"{key}={tags[key]}"
            for key in ("historic", "highway", "public_transport")
            if tags.get(key)
        )
        ownership = {tags.get("ownership"), tags.get("operator:type")}
        if labels & PUBLIC or ownership & {
            "public",
            "government",
            "municipal",
            "state",
        }:
            return (
                "PUBLIC_INSTITUTION",
                "Государственная или муниципальная рубрика либо оператор",
            )
        if labels & NON_COMMERCIAL:
            return "NON_COMMERCIAL", "Рубрика общественного объекта или инфраструктуры"
        if labels & COMMERCIAL:
            return "COMMERCIAL", "Коммерческая рубрика OSM"
        if any(
            key in SPECIFIC_SECTORS and value and value not in GENERIC
            for key, _, value in (label.partition("=") for label in labels)
        ):
            return "COMMERCIAL", "Конкретная рубрика торговли, ремесла или производства"
        if labels & OWNERSHIP_SENSITIVE and ownership & {
            "private",
            "commercial",
            "business",
            "for-profit",
        }:
            return "COMMERCIAL", "Деловая рубрика и явный признак частного оператора"
        if labels & OWNERSHIP_SENSITIVE:
            return "UNCERTAIN", "По рубрике нельзя определить тип оператора"
        return "UNCERTAIN", "Сохранённых признаков недостаточно для классификации"


def configured_weights():
    overrides = json.loads(os.getenv("LEAD_SCORE_WEIGHTS") or "{}")
    if not isinstance(overrides, dict) or set(overrides) - DEFAULT_WEIGHTS.keys():
        raise ValueError("LEAD_SCORE_WEIGHTS must contain known scoring criteria")
    weights = DEFAULT_WEIGHTS | overrides
    if (
        any(type(value) is not int or value < 0 for value in weights.values())
        or sum(weights.values()) != 100
        or any(weights[key] != 0 for key in ZERO_WEIGHT)
    ):
        raise ValueError(
            "Ranking weights must be non-negative integers totaling 100; common conditions and unaudited contacts have zero weight"
        )
    return weights


def score_band(score: int):
    if score >= 80:
        return "VERY_PROMISING"
    if score >= 65:
        return "PROMISING"
    if score >= 45:
        return "MEDIUM"
    return "LOW"


def assess(row, weights):
    tags = row["tags"]
    kind, reason = BusinessQualificationEngine.classify(row["categories"], tags)
    if row.get("manual_qualification"):
        kind = row["manual_qualification"]
        reason = row["manual_reason"]
    good_name = not row["empty_name"] and not row["suspicious_name"]
    valid_category = row["category_review"] not in {"generic", "inconsistent"}
    phone = row.get("listed_business_phone", False)
    hours = bool(tags.get("opening_hours"))
    brand = bool(tags.get("brand"))
    rating = row["rating"] is not None
    priority = 10 if set(row["categories"]) & HIGH_PRIORITY else 6
    if row["category"] == "office=company":
        priority = 5
    criteria = {
        "phone": (
            int(phone),
            1,
            "Номер сверён с опубликованным деловым источником. Возможность дозвона не проверялась"
            if phone
            else "Есть только признак телефона либо значение недоступно",
        ),
        "address": (0, 1, "Полный адрес — условие отбора"),
        "commercial": (0, 1, reason),
        "website": (0, 1, "Сайт в OSM и результат проверки учитываются при отборе"),
        "completeness": (
            3 * hours + brand + rating,
            5,
            f"Часы работы: {'да' if hours else '—'}, бренд: {'да' if brand else '—'}, рейтинг: {'да' if rating else '—'}",
        ),
        "additional_contact": (
            0,
            1,
            "Дополнительные каналы без подтверждённого значения дают 0 баллов",
        ),
        "category_priority": (
            priority if kind == "COMMERCIAL" else 0,
            10,
            "Приоритет рубрики для сайта, витрины или каталога",
        ),
        "freshness": (0, 1, "Дата общего снимка показана отдельно"),
    }
    breakdown = {}
    for key, (numerator, denominator, description) in criteria.items():
        maximum = weights[key]
        breakdown[key] = {
            "points": (maximum * numerator + denominator // 2) // denominator,
            "maximum": maximum,
            "reason": description,
        }
    valid_data = good_name and valid_category and not row["invalid_coordinates"]
    confidence = "LOW"
    if valid_data and kind == "COMMERCIAL":
        confidence = (
            "HIGH"
            if (
                tags.get("operator:type") in {"private", "commercial"}
                and row["complete_address"]
                and row["has_phone"]
            )
            else "MEDIUM"
        )
    return (
        kind,
        sum(item["points"] for item in breakdown.values()),
        breakdown,
        confidence,
    )
