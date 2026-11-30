"""Convert downloaded OSM /relation/{id}/full XML files to the city configuration."""

import json
import sys
from pathlib import Path
from xml.etree import ElementTree

from shapely import LineString, MultiPolygon, Polygon, polygonize_full, union_all
from shapely.geometry import mapping

RELATIONS = (1273067, 4734875, 4734876, 4734884, 4734897)


def rings(lines):
    polygons, cuts, dangles, invalid = polygonize_full(lines)
    if any(not item.is_empty for item in (cuts, dangles, invalid)):
        raise ValueError("OSM relation has incomplete or invalid rings")
    return [ring.exterior.coords[:] for ring in polygons.geoms]


def read_boundary(path, relation_id):
    root = ElementTree.parse(path).getroot()
    nodes = {
        node.get("id"): (float(node.get("lon")), float(node.get("lat")))
        for node in root.findall("node")
    }
    ways = {
        way.get("id"): [nd.get("ref") for nd in way.findall("nd")]
        for way in root.findall("way")
    }
    relation = root.find(f"relation[@id='{relation_id}']")
    tags = {tag.get("k"): tag.get("v") for tag in relation.findall("tag")}
    if tags["boundary"] != "administrative":
        raise ValueError("Expected an administrative boundary")
    lines = {"outer": [], "inner": []}
    for member in relation.findall("member"):
        role = member.get("role")
        if role in lines:
            if member.get("type") != "way":
                raise ValueError("Unexpected nested boundary member")
            lines[role].append(
                LineString([nodes[node] for node in ways[member.get("ref")]])
            )
    outers = [Polygon(ring) for ring in rings(lines["outer"])]
    holes = [Polygon(ring) for ring in rings(lines["inner"])]
    if any(sum(outer.covers(hole) for outer in outers) != 1 for hole in holes):
        raise ValueError("Unassigned inner ring")
    geom = MultiPolygon(
        [
            Polygon(
                outer.exterior, [hole.exterior for hole in holes if outer.covers(hole)]
            )
            for outer in outers
        ]
    )
    if geom.is_empty or not geom.is_valid:
        raise ValueError(f"Invalid geometry for relation {relation_id}")
    properties = {
        "name": tags["name"],
        "osm_relation_id": relation_id,
        "osm_version": int(relation.get("version")),
        "osm_updated_at": relation.get("timestamp"),
        "admin_level": int(tags["admin_level"]),
    }
    return geom, properties


def main():
    folder, output, reviewed_at = sys.argv[1:]
    features = []
    geometries = []
    for relation_id in RELATIONS:
        geometry, properties = read_boundary(
            folder + f"/leadradar-boundary-{relation_id}.xml", relation_id
        )
        geometries.append(geometry)
        features.append(
            {"type": "Feature", "geometry": mapping(geometry), "properties": properties}
        )
    city = geometries[0]
    district_union = union_all(geometries[1:])
    outside_ratio = district_union.difference(city).area / city.area
    missing_ratio = city.difference(district_union).area / city.area
    overlap_ratio = (
        sum(d.area for d in geometries[1:]) - district_union.area
    ) / city.area
    if max(outside_ratio, missing_ratio, overlap_ratio) > 0.001:
        raise ValueError("Districts do not partition the city within 0.1%")
    print(
        f"District coverage: outside={outside_ratio:.8%}, missing={missing_ratio:.8%}, overlap={overlap_ratio:.8%}"
    )
    document = {
        "type": "FeatureCollection",
        "center": [39.5978, 52.6088],
        "bbox": list(city.bounds),
        "reviewed_at": reviewed_at,
        "attribution": "© OpenStreetMap contributors",
        "license": "https://www.openstreetmap.org/copyright",
        "features": features,
    }
    Path(output).write_text(
        json.dumps(document, ensure_ascii=False, separators=(",", ":")) + "\n"
    )


if __name__ == "__main__":
    main()
