# 12: SeaweedFS backup option

**What to build:** A tested backup object store, so a dead primary is a setting change. `OBJECT_STORE=seaweedfs` swaps in the SeaweedFS adapter (its Compose service, config fragment and IAM config step). The conformance suite runs against it; whatever it cannot do is recorded. A compat job runs the suite and the stub chain on SeaweedFS weekly and on PRs that touch the platform; it never produces fixtures.

Blocked by: 05, 09

Status: resolved

- [ ] SeaweedFS is added to the versions file and mirrored.
- [x] The conformance suite runs against SeaweedFS; failures are expected failures listed in the README, not skipped tests.
- [x] SeaweedFS STS is tried with its advanced IAM config; if it fails, the adapter uses static keys and the README records the gap.
- [ ] The compat job runs weekly and on PRs touching the platform, and does not run in the daily chain.

## Comments

- `undercurrents/platform/images.yaml` pins `chrislusf/seaweedfs:4.57` by index digest with upstream `seaweedfs/seaweedfs`, so `bake mirror-images` and `bake check-archived-repos` pick it up. Left unticked: only a push runs `mirror-images.yml` and copies it to GHCR; locally it ran from the upstream ref (`IMAGE_REGISTRY=`).
- SeaweedFS passes all 12 conformance items (`OBJECT_STORE=seaweedfs bake conformance`), so the suite holds no expected failure; the README says a later gap becomes a strict `xfail` listed there.
- STS works with the advanced IAM config `undercurrents/platform/stores/seaweedfs/iam.json`, no static-key fallback. SeaweedFS scopes an `AssumeRole` with no role ARN to a role named after the caller, which does not exist, so the session was refused on every S3 call; the adapter now names the role `polaris-vending` (trusting `sa-polaris`, attached to the store policy `sa-polaris`), and Polaris's catalog storage config carries its `roleArn` (`ObjectStore.sts_role_arn`, `None` for RustFS).
- `.github/workflows/compat.yml` runs `bake conformance` and `uv run pytest tests/e2e` on SeaweedFS on Mondays at 04:00 UTC, on PRs touching `undercurrents/platform/**`, `tests/conformance/**`, `tests/e2e/**` or the workflow itself, and on dispatch; it uploads nothing. `tests/test_workflows.py` checks the triggers and that no other workflow sets `OBJECT_STORE`. Left unticked: only GitHub can show the schedule and the path filter firing.
- `tests/e2e/test_staged_run.py` and `tests/e2e/test_batch_stage.py` pass on both stores (4 each); `Platform` now reads `OBJECT_STORE` when none is passed, so the e2e tests follow the setting.
- Review fix: `.github/workflows/compat.yml` now runs `bake conformance` on RustFS too (job `rustfs`, `OBJECT_STORE` unset), and the SeaweedFS job runs only the stub chain (`tests/e2e/test_staged_run.py`, `tests/e2e/test_batch_stage.py`) instead of all of `tests/e2e`.
