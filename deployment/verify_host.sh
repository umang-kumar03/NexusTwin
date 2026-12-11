#!/usr/bin/env bash
# Run on the target Docker host. Supply the plaintext test bearer as stdin.
set -euo pipefail
cd "$(dirname "$0")/.."
IFS= read -r bearer
[[ -n "$bearer" ]]
: "${NEXUSTWIN_DEPLOY_ENV:?Set the absolute path to the deployment environment file}"
compose=(docker compose --env-file "$NEXUSTWIN_DEPLOY_ENV" -f docker-compose.yml
  -f docker-compose.protected.yml -f deployment/compose.host.yml)
cid=$("${compose[@]}" ps -q api)
[[ -n "$cid" ]]
[[ $(docker inspect --format '{{len .HostConfig.PortBindings}}' "$cid") == 0 ]]

printf '%s\n' "$bearer" | "${compose[@]}" exec -T api python -c '
import json
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen

token = sys.stdin.readline().strip()
base = "http://127.0.0.1:8000"
def check(path, status, headers=None):
    try:
        with urlopen(Request(base + path, headers=headers or {}), timeout=30) as response:
            assert response.status == status, (path, response.status, status)
            return response.read()
    except HTTPError as exc:
        assert exc.code == status, (path, exc.code, status)
        if status == 401:
            assert exc.headers.get("WWW-Authenticate") == "Bearer"
assert json.loads(check("/health", 200)) == {"status": "ok"}
check("/kpis", 401, {"X-Role": "admin"})
check("/docs", 401)
auth = {"Authorization": "Bearer " + token, "X-Role": "admin"}
assert "kpis" in json.loads(check("/kpis", 200, auth))
check("/audit", 403, auth)
print("Protected API and viewer permissions passed.")
'
"${compose[@]}" exec -T dashboard python -c '
from urllib.request import urlopen
with urlopen("http://127.0.0.1:8501/_stcore/health", timeout=15) as response:
    assert response.status == 200 and response.read().strip() == b"ok"
print("Private Streamlit health passed.")
'
if [[ -n "${NEXUSTWIN_VERIFY_URL:-}" ]]; then
  [[ "$NEXUSTWIN_VERIFY_URL" == https://* ]]
  [[ $(curl --proto '=https' --fail --silent --show-error --max-time 15 \
    "${NEXUSTWIN_VERIFY_URL%/}/_stcore/health") == ok ]]
  echo "HTTPS ingress health passed. Authenticated browser verification is still required."
fi
