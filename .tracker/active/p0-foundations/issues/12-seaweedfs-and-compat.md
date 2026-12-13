# 12: SeaweedFS and compat

**What to build:** The backup object store: `OBJECT_STORE=seaweedfs` swaps in the SeaweedFS adapter, the conformance suite runs against it, and a compat job runs the suite and the stub chain on SeaweedFS from `ci.yml` and `cd.yml` (every PR, `main` and weekly). It never produces fixtures.

Blocked by: 11

Status: needs-triage

- [ ] SeaweedFS is in the versions file and mirrored.
- [ ] Its failures are expected failures listed in the README, not skipped tests.
- [ ] The compat job runs after the mirror and not in the daily chain.
