# 07: Deploying `n` and `p`, and `main` deploying all three

Status: resolved

Blocked by: 03, 06

Before starting, the owner makes by hand: the `deploy-n` and `deploy-p` labels, and the `n` and `p` GitHub Environments with the owner as required reviewer on `p` (see `../spec.md`, "Further Notes").

**What to build:** From `../spec.md` ("Workflows"). `ci.yml` calls `deploy-env.yml` for `deploy-n` and `deploy-p` as it does for `deploy-d`. The stage and publish jobs run in the GitHub Environment named after the env, so `p` waits for approval. `cd.yml` gains a logical-date job and one matrix job over `d`, `n` and `p` with `fail-fast: false`, owning each lock as the commit SHA and releasing it in a job that always runs; `cd.yml` never cancels.

**Acceptance:**

- [x] Workflow tests: each `deploy-*` label calls `deploy-env.yml` for its env after `e2e`; stage and publish jobs use the env's GitHub Environment; `cd.yml` runs one `d`/`n`/`p` matrix with `fail-fast: false`; a `main` deploy releases its lock in an always-run job; a PR deploy leaves release to `pr-unlock.yml`.
- [x] Demo: a PR labelled `deploy-n` publishes under `/e2e-data-platform-in-a-box/n/`; a PR labelled `deploy-p` waits for approval, then publishes the root and keeps `d/` and `n/`.
- [x] The `main` deploy is checked by the workflow tests here; its first live run is the P0 milestone (PR 17).
- [x] `bake lint`, `bake test` and `bake foreach test` pass.

## Comments

- 2026-12-15, implement: the Demo item stays unticked. It needs live PR runs with the hand-made `deploy-n` and `deploy-p` labels and the `n` and `p` GitHub Environments, which an agent working on the local `feat/deploy` branch cannot do.
- 2026-12-15, implement: a `p` deploy asks for one approval per job in the `p` Environment, three per deploy (`stage-2-batch`, `stage-5-site`, `publish`), because the spec puts every stage and publish job in it. Kept per spec. The jobs run one after another, so GitHub cannot batch them into one review. One approval would need a single gate job in the Environment with the stages outside it, which the spec rules out, and it would drop the Environment's secrets and protection from the stages that later read them.
- 2026-12-15, implement: the `cd.yml` `deploy` job runs only when `github.ref` is `refs/heads/main`, because `cd.yml` also runs on `workflow_dispatch`, which can name any branch, and `d` and `n` have no approval.
- Demo done on PR #7: `n` published under `/n/`, `p` published the root and kept `d/` and `n/`. The first run asked for three approvals on `p`; on the owner's call, a PR's `p` deploy now waits once in `p-approval` and `main` not at all, shown by [run 49523404681](https://github.com/wislertt/e2e-data-platform-in-a-box/actions/runs/49523404681).
