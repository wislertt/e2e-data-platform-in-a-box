#!/usr/bin/env bash
# Catalog pay, principals sa-spark (writer) and sa-trino (reader), through Polaris's management REST API.
# Writes the principals' client credentials to .state/principals.env for Spark and Trino.
set -euo pipefail
cd "$(dirname "$0")"

base="http://$(docker compose port polaris 8181)"
mgmt="$base/api/management/v1"

token() {
  curl --fail-with-body -sS "$base/api/catalog/v1/oauth/tokens" \
    -d grant_type=client_credentials -d "client_id=$1" -d "client_secret=$2" -d scope=PRINCIPAL_ROLE:ALL |
    jq -r .access_token
}
api() {
  local method=$1 path=$2 body=${3:-}
  curl --fail-with-body -sS -X "$method" "$mgmt$path" \
    -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' ${body:+-d "$body"}
}

TOKEN=$(token root s3cr3t)

api POST /catalogs '{
  "catalog": {
    "name": "pay",
    "type": "INTERNAL",
    "properties": {"default-base-location": "s3://bkt-d-pay-raw-spk0/pay"},
    "storageConfigInfo": {
      "storageType": "S3",
      "allowedLocations": ["s3://bkt-d-pay-raw-spk0/pay"],
      "endpoint": "http://rustfs:9000",
      "stsEndpoint": "http://rustfs:9000",
      "pathStyleAccess": true,
      "region": "us-east-1"
    }
  }
}' >/dev/null

grant_role() {
  local role=$1 p
  shift
  api POST /catalogs/pay/catalog-roles "{\"catalogRole\": {\"name\": \"cr-$role\"}}" >/dev/null
  for p in "$@"; do
    api PUT "/catalogs/pay/catalog-roles/cr-$role/grants" "{\"grant\": {\"type\": \"catalog\", \"privilege\": \"$p\"}}" >/dev/null
  done
}
grant_role writer CATALOG_MANAGE_CONTENT
grant_role reader NAMESPACE_LIST NAMESPACE_READ_PROPERTIES TABLE_LIST TABLE_READ_PROPERTIES TABLE_READ_DATA

mkdir -p .state
: >.state/principals.env
add_principal() {
  local sa=$1 role=$2 var=$3 creds
  creds=$(api POST /principals "{\"principal\": {\"name\": \"$sa\"}}")
  api POST /principal-roles "{\"principalRole\": {\"name\": \"pr-$sa\"}}" >/dev/null
  api PUT "/principals/$sa/principal-roles" "{\"principalRole\": {\"name\": \"pr-$sa\"}}" >/dev/null
  api PUT "/principal-roles/pr-$sa/catalog-roles/pay" "{\"catalogRole\": {\"name\": \"cr-$role\"}}" >/dev/null
  echo "$var=$(jq -r '.credentials.clientId + ":" + .credentials.clientSecret' <<<"$creds")" >>.state/principals.env
}
add_principal sa-spark writer SPARK_CREDENTIAL
add_principal sa-trino reader TRINO_CREDENTIAL
echo "polaris: catalog pay, principals sa-spark (writer) and sa-trino (reader) ready"
