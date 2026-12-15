# 07: Deploying `n` and `p`, and `main` deploying all three

Status: ready-for-agent

Blocked by: 03, 06

Before starting, the owner makes by hand: the `deploy-n` and `deploy-p` labels, and the `n` and `p` GitHub Environments with the owner as required reviewer on `p` (see `../spec.md`, "Further Notes").

**What to build:** From `../spec.md` ("Workflows"). `ci.yml` calls `deploy-env.yml` for `deploy-n` and `deploy-p` as it does for `deploy-d`. The stage and publish jobs run in the GitHub Environment named after the env, so `p` waits for approval. `cd.yml` gains a logical-date job and one matrix job over `d`, `n` and `p` with `fail-fast: false`, owning each lock as the commit SHA and releasing it in a job that always runs; `cd.yml` never cancels.

**Acceptance:**

- [ ] Workflow tests: each `deploy-*` label calls `deploy-env.yml` for its env after `e2e`; stage and publish jobs use the env's GitHub Environment; `cd.yml` runs one `d`/`n`/`p` matrix with `fail-fast: false`; a `main` deploy releases its lock in an always-run job; a PR deploy leaves release to `pr-unlock.yml`.
- [ ] Demo: a PR labelled `deploy-n` publishes under `/e2e-data-platform-in-a-box/n/`; a PR labelled `deploy-p` waits for approval, then publishes the root and keeps `d/` and `n/`.
- [ ] The `main` deploy is checked by the workflow tests here; its first live run is the P0 milestone (PR 17).
- [ ] `bake lint`, `bake test` and `bake foreach test` pass.
