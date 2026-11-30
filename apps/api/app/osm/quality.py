from psycopg.types.json import Jsonb

from app.osm.overpass import CITY

HAS_ADDRESS = "NULLIF(btrim(address), '') IS NOT NULL"

# Read source tags so inherited addresses still have provenance.
COMPLETE_ADDRESS = """
    COALESCE(tags->>'addr:full', '') ~ '[0-9]'
    OR (
        (NULLIF(btrim(tags->>'addr:street'), '') IS NOT NULL
         OR NULLIF(btrim(tags->>'addr:place'), '') IS NOT NULL)
        AND COALESCE(tags->>'addr:housenumber', '') ~ '[0-9]'
    )
"""

ASSESS = f"""
WITH city AS MATERIALIZED (SELECT ST_GeomFromGeoJSON(%(city_geometry)s::jsonb) AS geometry),
address_flags AS MATERIALIZED (
    SELECT canonical_id, bool_or({COMPLETE_ADDRESS}) AS complete_address
    FROM osm_lipetsk_objects GROUP BY canonical_id
), flags AS MATERIALIZED (
    SELECT b.*, address_flags.complete_address,
        b.name ~ '^[[:space:]]*$' AS empty_name,
        b.name !~ '^[[:space:]]*$' AND (
            b.name !~ '[[:alpha:]]'
            OR lower(btrim(b.name)) IN
                ('без названия', 'нет названия', 'неизвестно', 'unknown', 'unnamed', 'n/a', 'fixme')
        ) AS suspicious_name,
        CASE
            WHEN (b.category = ANY(b.categories)) IS NOT TRUE
                 OR split_part(b.category, '=', 2) = ''
                 OR NOT (split_part(b.category, '=', 2) = ANY (
                     string_to_array(COALESCE(b.tags->>split_part(b.category, '=', 1), ''), ';')
                 )) THEN 'inconsistent'
            WHEN split_part(b.category, '=', 2) IN ('yes', 'other', 'unknown', 'fixme')
                THEN 'generic'
            WHEN b.categories && ARRAY[
                'office=government', 'amenity=community_centre', 'amenity=library',
                'amenity=school', 'amenity=kindergarten', 'amenity=university',
                'amenity=college', 'amenity=social_facility'
            ] THEN 'public_or_community'
        END AS category_review,
        NOT COALESCE(
            ST_X(b.location) BETWEEN -180 AND 180
            AND ST_Y(b.location) BETWEEN -90 AND 90
            AND ST_Covers(city.geometry, b.location), false
        ) AS invalid_coordinates
    FROM osm_lipetsk_objects b JOIN address_flags ON address_flags.canonical_id=b.id
    CROSS JOIN city WHERE b.id=b.canonical_id
)
SELECT flags.*,
       (website_status='NOT_TAGGED_IN_OSM' AND has_phone AND ({HAS_ADDRESS})
        AND complete_address AND NOT empty_name AND NOT suspicious_name
        AND category_review IS NULL AND NOT invalid_coordinates) AS potential_lead
FROM flags
"""

COUNTS = f"""
SELECT
 count(*) FILTER (WHERE website_status='NOT_TAGGED_IN_OSM' AND has_phone) AS no_site_with_phone,
 count(*) FILTER (WHERE website_status='NOT_TAGGED_IN_OSM' AND NOT has_phone) AS no_site_without_phone,
 count(*) FILTER (WHERE website_status='NOT_TAGGED_IN_OSM' AND ({HAS_ADDRESS})) AS no_site_with_address,
 count(*) FILTER (WHERE website_status='NOT_TAGGED_IN_OSM' AND has_phone
                        AND ({HAS_ADDRESS})) AS no_site_with_phone_and_address,
 count(*) FILTER (WHERE website_status='TAGGED_IN_OSM' AND has_phone) AS site_with_phone,
 count(*) FILTER (WHERE website_status='NOT_TAGGED_IN_OSM' AND has_phone
                        AND ({HAS_ADDRESS}) AND complete_address) AS no_site_with_phone_and_complete_address,
 count(*) FILTER (WHERE potential_lead) AS potential_leads,
 count(*) FILTER (WHERE empty_name) AS empty_names,
 count(*) FILTER (WHERE suspicious_name) AS suspicious_names,
 count(*) FILTER (WHERE category_review='inconsistent') AS inconsistent_categories,
 count(*) FILTER (WHERE category_review='generic') AS generic_categories,
 count(*) FILTER (WHERE category_review='public_or_community') AS public_or_community_categories,
 count(*) FILTER (WHERE invalid_coordinates) AS invalid_coordinates,
 count(*) FILTER (WHERE NOT ({HAS_ADDRESS})) AS missing_addresses,
 count(*) FILTER (WHERE ({HAS_ADDRESS}) AND NOT complete_address) AS incomplete_addresses
FROM assessed
"""

EXISTING_GROUPS = """
SELECT
    member.osm_type AS member_type, member.osm_id AS member_id, member.name,
    representative.osm_type AS canonical_type, representative.osm_id AS canonical_osm_id,
    member.address, member.category,
    ROUND(ST_Distance(member.location::geography, representative.location::geography)::numeric, 1)
        AS distance_m
FROM osm_lipetsk_objects member
JOIN osm_lipetsk_objects representative ON representative.id=member.canonical_id
WHERE member.id<>member.canonical_id
ORDER BY member.osm_type, member.osm_id
"""

REVIEW_PAIRS = """
WITH labeled AS (
    SELECT id, canonical_id, osm_type, osm_id, name, categories, address, location,
           btrim(regexp_replace(replace(lower(name), 'ё', 'е'), '[^[:alnum:]_]+', ' ', 'g')) AS label
    FROM osm_lipetsk_objects
)
SELECT a.osm_type AS left_type, a.osm_id AS left_id, b.osm_type AS right_type, b.osm_id AS right_id,
    a.name, a.address AS left_address, b.address AS right_address,
    ROUND(ST_Distance(a.location::geography, b.location::geography)::numeric, 1) AS distance_m
FROM labeled a JOIN labeled b
ON a.id < b.id AND a.canonical_id<>b.canonical_id AND a.osm_type<>b.osm_type
    AND a.label<>'' AND a.label=b.label AND a.categories && b.categories
    AND ST_DWithin(a.location::geography, b.location::geography, 25)
ORDER BY distance_m, a.osm_type, a.osm_id, b.osm_type, b.osm_id
"""


def geometry_params():
    return {"city_geometry": Jsonb(CITY["geometry"])}


async def audit_details(connection):
    params = geometry_params()
    cursor = await connection.execute(f"WITH assessed AS ({ASSESS}) {COUNTS}", params)
    counts = await cursor.fetchone()
    cursor = await connection.execute(EXISTING_GROUPS)
    existing = await cursor.fetchall()
    cursor = await connection.execute(REVIEW_PAIRS)
    pairs = await cursor.fetchall()
    cursor = await connection.execute(
        f"""
        SELECT osm_type, osm_id, name, category, district, address FROM ({ASSESS}) assessed
        WHERE potential_lead ORDER BY category, osm_type, osm_id LIMIT 6
        """,
        params,
    )
    examples = await cursor.fetchall()
    cursor = await connection.execute(
        f"""
        SELECT district, count(*) AS count FROM ({ASSESS}) assessed
        WHERE potential_lead GROUP BY district ORDER BY district
        """,
        params,
    )
    lead_districts = await cursor.fetchall()
    return {
        "counts": counts,
        "duplicate_groups": existing,
        "duplicate_candidates": pairs,
        "examples": examples,
        "lead_districts": lead_districts,
    }
