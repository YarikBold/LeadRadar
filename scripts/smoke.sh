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
