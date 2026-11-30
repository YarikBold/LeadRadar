#!/usr/bin/env bash
set -euo pipefail

base_url="${1:-http://127.0.0.1:8080}"
curl --fail --silent --show-error --max-time 10 "$base_url/health" |
  python3 -c 'import json, sys; assert json.load(sys.stdin) == {"status": "ok"}'
curl --fail --silent --show-error --max-time 10 "$base_url/ready" |
  python3 -c 'import json, sys; assert json.load(sys.stdin) == {
    "status": "ready", "checks": {"postgis": "ok", "redis": "ok"}
  }'
curl --fail --silent --show-error --max-time 10 "$base_url/" |
  python3 -c 'import sys; assert "<title>LeadRadar RU" in sys.stdin.read()'

curl --fail --silent --show-error --max-time 10 "$base_url/api/v1/lipetsk/boundary" |
  python3 -c 'import json, sys; areas = json.load(sys.stdin)["features"]; assert len(areas) == 5; assert areas[0]["properties"]["osm_relation_id"] == 1273067'
curl --fail --silent --show-error --max-time 10 "$base_url/api/v1/lipetsk/summary" |
  python3 -c 'import json, sys; summary = json.load(sys.stdin); assert summary["total"] == summary["with_website"] + summary["without_website"]; assert len(summary["districts"]) >= 4'
curl --fail --silent --show-error --max-time 10 "$base_url/api/v1/lipetsk/quality" |
  python3 -c 'import json, sys; audit = json.load(sys.stdin); assert audit["counts"]["potential_leads"] <= audit["summary"]["total"]'
curl --fail --silent --show-error --max-time 10 "$base_url/api/v1/lipetsk/top" |
  python3 -c 'import json, sys; data = json.load(sys.stdin); assert len(data["items"]) <= min(100, data["metrics"]["total"])'
