#!/usr/bin/env bash
set -euo pipefail

dashboard_url="http://127.0.0.1:${OMNITWIN_DASHBOARD_PORT:-8501}"
api_url="http://127.0.0.1:${OMNITWIN_API_PORT:-8009}"

wait_for_http() {
    for attempt in {1..60}; do
        if curl --fail --silent --max-time 5 "$1" >/dev/null; then
            return
        fi
        sleep 1
    done
    printf 'Service did not respond at %s\n' "$1" >&2
    return 1
}

wait_for_http "$dashboard_url/_stcore/health"
wait_for_http "$api_url/health"
curl --fail --silent --show-error "$api_url/health" | python -c '
import json, sys
health = json.load(sys.stdin)
assert health["status"] == "ok" and health["data_quality_passed"] and health["audit_chain_valid"], health
'
curl --fail --silent --show-error "$api_url/kpis" | python -c '
import json, sys
data = json.load(sys.stdin)
assert data["kpis"]["revenue"] > 0 and data["provenance"], data
'
curl --fail --silent --show-error "$api_url/sql" \
    -H "X-Role: analyst" -H "Content-Type: application/json" \
    --data '{"query":"SELECT COUNT(*) AS total FROM orders"}' | python -c '
import json, sys
data = json.load(sys.stdin)
assert int(data["rows"][0]["total"]) > 0, data
'
printf '%s\n' "Dashboard health, API health, KPIs and SQLite ingestion checks passed."
