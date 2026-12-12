# 10: State store, `p` and `n`

**What to build:** State that survives between business days. A state store with a `local` backend (default) and a `github-release` backend (chosen by an env var), with push, pull, reset and rollback. `p` restores its state, runs the business day, and pushes the state back; it always keeps its last 3 state assets. `deploy-p` and `deploy-n` labels deploy like `deploy-d`; `n` starts from the seed and deploys to `/n/`, `p` to the site root. This reaches the P0 cut line.

Blocked by: 09

Status: ready-for-agent

- [ ] Two `p` runs on consecutive business days show 2 rows on the root site.
- [ ] The `state` release keeps exactly the last 3 assets; rollback restores an older one and the next run continues from it.
- [ ] Reset empties the state; the next run rebuilds from the seed.
- [ ] Push, pull, reset and rollback are tested against the local backend, including the keep-3 rule.
- [ ] `n` deploys to `/n/` from the seed, holding its env lock like `d`.
- [ ] A missed business day is caught up one day at a time on the next run.
