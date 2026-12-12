# 10: State store, `p` and `n`

**What to build:** State that survives between business days. A state store with a `local` backend (default) and a `github-release` backend (chosen by an env var), with push, pull, reset and rollback. `p` restores its state, runs the business day, and pushes the state back; it always keeps its last 3 state assets. `deploy-p` and `deploy-n` labels deploy like `deploy-d`; `n` starts from the seed and deploys to `/n/`, `p` to the site root. This reaches the P0 cut line.

Blocked by: 09

Status: ready-for-agent

- [x] Two `p` runs on consecutive business days show 2 rows on the root site.
- [ ] The `state` release keeps exactly the last 3 assets; rollback restores an older one and the next run continues from it.
- [x] Reset empties the state; the next run rebuilds from the seed.
- [x] Push, pull, reset and rollback are tested against the local backend, including the keep-3 rule.
- [ ] `n` deploys to `/n/` from the seed, holding its env lock like `d`.
- [x] A missed business day is caught up one day at a time on the next run.

## Comments

- Proven locally: `bakelib_next/tests/test_state_store.py` runs `bake state push|pull|list|rollback|reset` on a test bakebook against the `local` backend and, through the fake `gh` in `bakelib_next/tests/fake_gh.py`, the `github-release` backend: keep-3, rollback to the previous or a named snapshot, the next push continuing from it, reset, dry runs, and the `state` release created as a prerelease not marked latest. `tests/e2e/test_p_state.py` runs `p` on Docker through the local backend as CI does (pull, `bake e2e --catch-up`, push, `bake down --volumes`): 2 rows on the root-built site after two days, a skipped day caught up (`stage-batch-2026-12-12` before `stage-batch-2026-12-13`, 4 rows), a rollback to day 11 followed by a run of day 12 showing 3 rows, keep-3 on the third push after it, and a reset followed by a run from the seed showing 1 row.
- Left unticked, only GitHub can show them: the keep-3 rule and rollback on the real `state` release (the `gh release` calls are proven only against the fake `gh`), and `n` deploying to `/n/` under `lock-n`. `deploy-n` calls `.github/workflows/deploy-env.yml` exactly like `deploy-d`, so `n` starts from the seed by the same construction.
- `p` in `.github/workflows/deploy-env.yml`: `stage-batch` runs `bake state pull` and `bake e2e --stage batch --catch-up`; `stage-site` runs `bake state push --label <business day>` after the site build, so the pushed snapshot holds the site export too. Every job of a deploy waits on the `business-day` job, which now targets the GitHub Environment named after the env, so `p`'s required approval comes before its state changes.
- Catch-up runs every missed day in one run, oldest first; in CI the batch stage loops the days and the site stage builds once for the last day.
