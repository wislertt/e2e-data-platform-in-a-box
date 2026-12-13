# 01: Business unit config and platform buckets

Status: ready-for-agent

Blocked by: None (can start immediately)

**What to build:** The groundwork from `../spec.md` ("Names and config", "Buckets"). One committed config holds the business unit `{code: "pay", name: "payments"}` and the fixed 4-character bucket suffix, with one name builder for `bkt-<env>-<bu>-<prefix>[-<platform>]-<suffix>` that the root bakebook reads today and PR 04's Terraform reads later. The object store leaf's `up` creates the platform's buckets for the current `ENV` (`raw` and `exp-site` in this PR) over S3, leaving existing ones alone. The architecture's "Naming" uses `<bu>` instead of `<domain>`, and the P0 table marks PRs 02 and 03 merged.

**Acceptance:**

- [ ] `bake up` then `aws s3 ls` lists `bkt-d-pay-raw-<suffix>` and `bkt-d-pay-exp-site-<suffix>`.
- [ ] A second `bake up` changes nothing and leaves objects in the buckets untouched.
- [ ] With `ENV=n`, the names carry `n`.
- [ ] The business unit code and the suffix are defined once; no other code spells them out.
- [ ] The object store leaf's tests cover bucket creation on `up` and an idempotent second `up`, in their own Compose project.
- [ ] The architecture's "Naming" and "Platform config" describe the business unit and the bucket creation as built, naming PR 04 as the move to Terraform.
- [ ] The P0 table in `.tracker/backlog/platform-plan/p0/spec.md` marks 02 and 03 merged.
- [ ] `bake lint`, `bake test` and `bake foreach test` pass.
