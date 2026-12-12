#!/usr/bin/env bash
# Round trip: Spark writes raw.hello through Polaris onto RustFS with vended credentials, Trino reads it back.
# Usage: spike/roundtrip.sh [--keep]   (--keep leaves the stack up for poking)
set -euo pipefail

cd "$(dirname "$0")"
export COMPOSE_PROJECT_NAME=e2e-spike
keep=${1:-}

down() {
  docker compose --profile tools down --volumes --remove-orphans >/dev/null 2>&1 || true
  rm -f .state/principals.env
}
down
if [[ "$keep" != "--keep" ]]; then trap down EXIT; fi

expected='1|hello|2026-12-11|12.34|2026-12-11 08:30:00.000000 UTC'

docker compose up --detach --wait rustfs postgres
./setup-store.sh
docker compose up --detach --wait polaris
./setup-polaris.sh
docker compose up --detach --wait trino

docker compose run --rm spark

actual=$(docker compose exec -T trino trino --output-format TSV \
  --execute "SELECT concat_ws('|', CAST(id AS varchar), note, CAST(business_date AS varchar), CAST(amount AS varchar), CAST(paid_at AS varchar)) FROM pay.raw.hello")

echo "trino read: $actual"
if [[ "$actual" != "$expected" ]]; then
  echo "FAIL: expected '$expected'" >&2
  exit 1
fi
echo "PASS: Trino read back the row Spark wrote"
