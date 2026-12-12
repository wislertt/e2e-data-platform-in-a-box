#!/usr/bin/env bash
# Bucket plus the store user Polaris uses for STS, through the RustFS admin API (rc CLI).
set -euo pipefail
cd "$(dirname "$0")"

rc() { docker compose run --rm --no-deps rc "$@"; }

rc bucket create --ignore-existing store/bkt-d-pay-raw-spk0
rc admin user add store polaris-sts polaris-sts-secret
rc admin policy create store polaris-sts /store/polaris-sts.json
rc admin policy attach store polaris-sts --user polaris-sts
rc admin user list store
