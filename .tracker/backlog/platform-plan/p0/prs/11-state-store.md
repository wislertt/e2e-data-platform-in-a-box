# 11: State store

Status: needs-triage

Blocked by: 10

**Goal:** `p` carries its state from one logical date to the next.

**Demo:** Two `p` runs on consecutive logical dates show 2 rows on the root site.

**Includes:**

- A state store with a `local` backend (default) and a `github-release` backend: push, pull, reset, rollback.
- `p` restores its state, runs the logical date and pushes it back, keeping its last 3 assets in one `state` release.
- `d` and `n` start from the seed.
- A missed logical date is caught up one day at a time.

**Acceptance:**

- [ ] Two `p` runs on consecutive logical dates show 2 rows on the root site.
- [ ] The `state` release keeps exactly the last 3 assets; rollback restores an older one and the next run continues from it.
- [ ] Push, pull, reset and rollback are tested against the local backend.

**To grill:**

- Port from `backup/p0-foundations`: `bakelib_next/src/bakelib_next/state_store.py`, `undercurrents/platform/core/state_volumes.py`, and their tests `bakelib_next/tests/test_state_store.py` and `tests/e2e/test_p_state.py`.
