# 12: SeaweedFS backup option

**What to build:** A tested backup object store, so a dead primary is a setting change. `OBJECT_STORE=seaweedfs` swaps in the SeaweedFS adapter (its Compose service, config fragment and IAM config step). The conformance suite runs against it; whatever it cannot do is recorded. A compat job runs the suite and the stub chain on SeaweedFS weekly and on PRs that touch the platform; it never produces fixtures.

Blocked by: 05, 09

Status: ready-for-agent

- [ ] SeaweedFS is added to the versions file and mirrored.
- [ ] The conformance suite runs against SeaweedFS; failures are expected failures listed in the README, not skipped tests.
- [ ] SeaweedFS STS is tried with its advanced IAM config; if it fails, the adapter uses static keys and the README records the gap.
- [ ] The compat job runs weekly and on PRs touching the platform, and does not run in the daily chain.
