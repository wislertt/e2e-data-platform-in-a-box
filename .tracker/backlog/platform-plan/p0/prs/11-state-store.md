# 11: State store

Status: needs-triage

Blocked by: 10

**Goal:** `p` carries its state between business days.

**Demo:** Two `p` runs on consecutive business days show 2 rows on the root site.

**Includes:**

- A state store with a `local` backend (default) and a `github-release` backend: push, pull, reset, rollback.
- `p` restores its state, runs the business day and pushes it back, keeping its last 3 assets in one `state` release.
- `d` and `n` start from the seed.
- A missed business day is caught up one day at a time.

**Acceptance:**

- [ ] Two `p` runs on consecutive business days show 2 rows on the root site.
- [ ] The `state` release keeps exactly the last 3 assets; rollback restores an older one and the next run continues from it.
- [ ] Push, pull, reset and rollback are tested against the local backend.
