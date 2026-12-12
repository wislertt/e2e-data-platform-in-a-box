# 09: Staged run in CI, deployed to `d`

**What to build:** The same staged run in GitHub Actions: one job per stage on `ubuntu-24.04-arm`, after a disk cleanup step, pulling images from GHCR. Each job stops its services, packs the state volumes (object store, Polaris's Postgres) and hands them to the next job as an artifact. A `deploy-d` label on a PR deploys that PR's site to `/d/` and holds the zerv env lock for `d` until the PR closes or loses the label.

Blocked by: 04, 06, 08, 16

Status: ready-for-agent

- [ ] Stage jobs run on `ubuntu-24.04-arm` with the cleanup step; the label is written directly in `runs-on`.
- [ ] Stage 5's job sees the row stage 2's job wrote, through the artifact.
- [ ] A PR with `deploy-d` deploys to `/d/`; a second PR with `deploy-d` waits for the lock.
- [ ] Closing or unlabelling the PR releases the lock.
- [ ] `d` starts from the seed on every deploy.
- [ ] Pages serves `/d/` from the `gh-pages` branch without touching the root.
- [x] `gh-pages` is kept as one orphan commit; each deploy replaces only its env's folder (root, `/d/`, `/n/`) and CI force-pushes that branch only.

## Comments

- Proven locally: `tests/test_pages.py` publishes to a bare git remote and checks that `gh-pages` stays one parentless commit, a `d` deploy replaces only `d/`, a `p` deploy replaces the root and keeps `d/`, `n/` and `CNAME`, `.nojekyll` is written, and `main` is untouched. `tests/e2e/test_staged_run.py::test_stage_5_sees_the_row_stage_2_wrote_through_the_packed_state` runs the CI job sequence on Docker (`bake e2e --stage batch`, `bake pack-state`, `bake down --volumes`, `bake unpack-state`, `bake e2e --stage site`) and the page shows 1 row for the day.
- Left unticked, only GitHub can show them: the stage jobs running on `ubuntu-24.04-arm` after `free-disk` (the label is written literally in `.github/workflows/deploy-env.yml`), the artifact carrying the tars between the two jobs, a `deploy-d` PR deploying and a second one waiting on `lock-d`, the release by `.github/workflows/pr-unlock.yml` on close or unlabel, and Pages serving `/d/`.
- `d` starts from the seed by construction: `stage-batch` restores no state, so it runs on an empty platform core on a fresh runner.
- A second `deploy-d` PR waits up to 3600 s (`wait_for_lock_timeout_in_sec`) and then fails; rerun it once the first PR closes or loses the label.
- `ci.yml` now also triggers on `labeled`, so adding `deploy-d` starts the deploy without a push; any other label also reruns CI.
