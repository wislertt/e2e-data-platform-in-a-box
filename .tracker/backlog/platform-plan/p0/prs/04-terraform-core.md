# 04: Terraform core

Status: needs-triage

Blocked by: 03

**Goal:** Buckets provisioned by Terraform against the object store, with Terraform's own state in the store.

**Demo:** `bake up` creates every bucket; a second `bake up` shows an empty plan.

**Includes:**

- Terraform `core`: every bucket through the `hashicorp/aws` provider against the store's S3 endpoint.
- S3 backend in the store: path-style, AWS checks skipped, `use_lockfile`. `bake` creates the state bucket before the first `init`.
- Every `bake up` plans and applies only when the plan has changes.
- The Terraform locking item of the conformance tests.

**Leaves out:** Postgres roles (PR 05), store users and STS (PR 06).

**Acceptance:**

- [ ] Buckets follow `bkt-<env>-pay-<prefix>[-<platform>]-<suffix>` with the fixed suffix from config.
- [ ] A second `bake up` shows an empty plan.
- [ ] Two concurrent Terraform operations block each other.

**To grill:**

- How Terraform itself is pinned and installed (mise, an image, or both), and whether it joins Renovate in PR 12.
- Port from `backup/p0-foundations`: `undercurrents/platform/terraform/core/`, `tests/conformance/lock-project/`.
