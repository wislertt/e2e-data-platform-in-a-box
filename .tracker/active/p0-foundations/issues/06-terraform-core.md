# 06: Terraform core

**What to build:** Terraform `core`: every bucket through the `hashicorp/aws` provider against the store's S3 endpoint, and the Postgres roles, with its state in the object store and locking on. `bake` creates the state bucket before the first `init`; every `bake up` plans and applies only when the plan has changes.

Blocked by: 05

Status: needs-triage

- [ ] Buckets follow `bkt-<env>-pay-<prefix>[-<platform>]-<suffix>` with the fixed suffix from config.
- [ ] A second `bake up` shows an empty plan.
- [ ] Two concurrent Terraform operations block each other.
