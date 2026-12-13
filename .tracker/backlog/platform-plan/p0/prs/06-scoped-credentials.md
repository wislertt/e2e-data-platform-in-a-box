# 06: Scoped credentials

Status: needs-triage

Blocked by: 05

**Goal:** Polaris hands out short-lived credentials scoped to a table's location, and the static key from PR 05 is gone.

**Demo:** A write inside the table's location succeeds with vended credentials; a write outside it is refused.

**Includes:**

- The store's users, policies and STS roles, created by an idempotent `bake` step behind the RustFS adapter.
- Polaris credential vending through the store's STS.
- The STS item of the conformance tests.

**Leaves out:** SeaweedFS's IAM (PR 13).

**Acceptance:**

- [ ] A rerun of the step reports nothing changed.
- [ ] STS credentials are scoped to one location: a write outside it is refused.
- [ ] A table written through Polaris with vended credentials reads back.
- [ ] Store-specific code lives only in the RustFS adapter.

**To grill:**

- Fact to check: RustFS's admin API for users and policies, and its STS with Polaris.
- If RustFS fails a must-pass item, swap the primary to SeaweedFS rather than add workarounds.
