# 03: Object store

Status: needs-triage

Blocked by: 01

**Goal:** RustFS up locally, and the component shape every later component copies.

**Demo:** `bake up` starts RustFS; the S3 contract tests pass locally and in CI.

**Includes:**

- The RustFS leaf: its own `pyproject.toml` (linked from the root by an editable path source), a sub bakebook with `bake up` and `bake down [--volumes]`, its Compose service, its tests.
- The versions file with its first entry (RustFS by tag and digest) and `bake images-env` writing the Compose env file. Each later PR adds only the images its components start.
- The S3 contract tests, parameterised by `OBJECT_STORE` (default `rustfs`): buckets, put and get, a refused second conditional PUT.
- The component's tests in CI, and a test of the CI pattern.

**Leaves out:** Terraform, IAM and STS, deploys, the GHCR mirror (Compose pulls the pinned upstream refs until PR 12).

**Acceptance:**

- [ ] `bake up` twice is a no-op; `bake down [--volumes]` stops it.
- [ ] The S3 contract tests pass against RustFS locally and in CI.
- [ ] `bake images-env` names each image `<IMAGE_REGISTRY>/<repository>:<tag>@<digest>`; an empty `IMAGE_REGISTRY` names the pinned upstream refs.
- [ ] A test checks the CI pattern: only `ci.yml`, `cd.yml`, `semantic-pull-request.yml` and `security.yml` have their own trigger, every other workflow runs from `ci.yml` or `cd.yml`, CI cancels a superseded run and CD never cancels.

**To grill:**

- Where the leaf lives (`undercurrents/platform/object-store/` or per store) and where the adapter seam sits, so PR 13 adds SeaweedFS beside it.
- Which parts of the component shape go to `bakelib_next` now, and which wait until a second component repeats them.
- Port from `backup/p0-foundations`: `undercurrents/platform/images.yaml`, `images.py`, `tests/test_images.py`, the RustFS service and tests.
