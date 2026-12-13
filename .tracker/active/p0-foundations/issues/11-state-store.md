# 11: State store, `n` and `p`

**What to build:** State that survives between business days: a state store with a `local` backend (default) and a `github-release` backend, with push, pull, reset and rollback. `p` restores its state, runs the business day and pushes it back, keeping its last 3 assets; `d` and `n` start from the seed. A missed business day is caught up one day at a time.

Blocked by: 10

Status: needs-triage

- [ ] Two `p` runs on consecutive business days show 2 rows on the root site.
- [ ] The `state` release keeps exactly the last 3 assets; rollback restores an older one and the next run continues from it.
- [ ] Push, pull, reset and rollback are tested against the local backend.
