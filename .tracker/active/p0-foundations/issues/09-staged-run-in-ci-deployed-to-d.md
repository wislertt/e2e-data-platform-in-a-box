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
- [ ] `gh-pages` is kept as one orphan commit; each deploy replaces only its env's folder (root, `/d/`, `/n/`) and CI force-pushes that branch only.
