# 13: Backup store

Status: needs-triage

Blocked by: 08

**Goal:** SeaweedFS as the tested backup object store.

**Demo:** `OBJECT_STORE=seaweedfs` runs the same conformance tests, and its known gaps show as expected failures.

**Includes:**

- The SeaweedFS adapter: Compose service, config fragment, IAM step.
- A compat job running the conformance tests and the stub chain on SeaweedFS from `ci.yml` and `cd.yml` (weekly, and on PRs that touch the platform). It never produces fixtures.
- SeaweedFS pinned in the object store leaf's pin file.

**Acceptance:**

- [ ] Its failures are expected failures listed in the README, not skipped tests.
- [ ] The compat job is not in the daily chain.

**To grill:**

- Fact to check: SeaweedFS STS with its advanced IAM config; if it fails, it stays on static keys and the README says so.
