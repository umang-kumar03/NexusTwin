#!/usr/bin/env bash
# Isolated protected-host smoke test with a disposable token and volume.
set -euo pipefail
cd "$(dirname "$0")/.."
scratch=$(mktemp -d)
export COMPOSE_PROJECT_NAME="nexustwin-host-check-$$"
export NEXUSTWIN_DEPLOY_ENV="$scratch/settings.env"
volume="$COMPOSE_PROJECT_NAME-artifacts"
docker volume create "$volume" >/dev/null
compose=(docker compose --env-file "$NEXUSTWIN_DEPLOY_ENV" -f docker-compose.yml
  -f docker-compose.protected.yml -f deployment/compose.host.yml)
cleanup() {
  result=$?
  if (( result != 0 )); then "${compose[@]}" logs --tail 40 || true; fi
  "${compose[@]}" down || true
  docker volume rm "$volume" >/dev/null || true
  rm -rf "$scratch"
}
trap cleanup EXIT
token=$(python3 -c 'import secrets; print(secrets.token_urlsafe(40))')
digest=$(printf '%s' "$token" | sha256sum | cut -d ' ' -f1)
cookie=$(python3 -c 'import secrets; print(secrets.token_urlsafe(40))')
cp deployment/streamlit-secrets.toml.example "$scratch/secrets.toml"
sed -i "s/REPLACE_WITH_RANDOM_SECRET/$cookie/" "$scratch/secrets.toml"
chmod o+r "$scratch/secrets.toml"
cat > "$NEXUSTWIN_DEPLOY_ENV" <<SETTINGS
NEXUSTWIN_STREAMLIT_SECRETS=$scratch/secrets.toml
NEXUSTWIN_OIDC_ROLES='{"https://identity.example.org":{"integration-viewer":"viewer"}}'
NEXUSTWIN_API_TOKEN_SHA256=$digest
NEXUSTWIN_ARTIFACT_VOLUME=$volume
NEXUSTWIN_DASHBOARD_PORT=0
SETTINGS
"${compose[@]}" config --quiet
"${compose[@]}" up -d --no-build --wait --wait-timeout 240
printf '%s\n' "$token" | deployment/verify_host.sh
"${compose[@]}" exec -T api python -c 'from pathlib import Path; Path("/app/artifacts/.host-smoke").touch()'
"${compose[@]}" up -d --no-build --wait --wait-timeout 90 --no-deps --force-recreate api
"${compose[@]}" exec -T api test -f /app/artifacts/.host-smoke
printf '%s\n' "$token" | deployment/verify_host.sh
