# 07: Store IAM and STS

**What to build:** The store's users, policies and STS roles, created by an idempotent `bake` step behind the RustFS adapter, so store-specific admin APIs stay out of Terraform and the rest of the code.

Blocked by: 06

Status: needs-triage

- [ ] A rerun of the step reports nothing changed.
- [ ] STS credentials are scoped to one location: a write outside it is refused.
- [ ] Store-specific code lives only in the RustFS adapter.
