#!/usr/bin/env bash
set -euo pipefail

# This validator prints names and status only. It never prints values.
runtime_env="${1:-/etc/matchpoint/matchpoint.env}"

if [[ ! -f "$runtime_env" ]]; then
  echo "runtime_env=missing"
  exit 2
fi

mode="$(stat -c '%a' -- "$runtime_env")"
if [[ "$mode" != "600" ]]; then
  echo "runtime_env_permissions=reject (expected 600)"
  exit 3
fi

required=(
  POSTGRES_IMAGE CLICKHOUSE_IMAGE REVERSE_PROXY_IMAGE
  POSTGRES_DB POSTGRES_USER POSTGRES_PASSWORD
  CLICKHOUSE_DB CLICKHOUSE_USER CLICKHOUSE_PASSWORD
  BACKEND_APPLICATION_DB BACKEND_APPLICATION_USER BACKEND_APPLICATION_PASSWORD
  BACKEND_WAREHOUSE_USER BACKEND_WAREHOUSE_PASSWORD JWT_SECRET_KEY
  MATCHPOINT_DOMAIN CORS_ORIGIN_1
)

missing=0
for key in "${required[@]}"; do
  if ! grep -qE "^${key}=[^[:space:]]+" "$runtime_env"; then
    echo "missing=${key}"
    missing=1
  fi
done

if (( missing != 0 )); then
  echo "runtime_env=invalid"
  exit 4
fi

if grep -qE '=(change_me|<[^>]+>|api\.example\.invalid|app\.example\.invalid)$' "$runtime_env"; then
  echo "runtime_env=contains-placeholder"
  exit 5
fi

echo "runtime_env=valid-shape"
echo "runtime_env_values=not displayed"
