# 06: The staged deploy of `d` from a PR

Status: ready-for-agent

Blocked by: 02, 04

**What to build:** From `../spec.md` ("Workflows"). `deploy-env.yml` (`workflow_call` only) deploys one env for one logical date: the environment lock through zerv's shared lock workflow with no wait, one job per stage on `ubuntu-24.04-arm` (download the previous `state-<env>-<stage>`, `bake handoff load`, `bake e2e <stage>`, `bake handoff save`, upload with 1-day retention; the last stage also uploads `state-<env>-final` with 7-day retention), then `bake publish-site`. A first job in `ci.yml` computes the logical date once, as yesterday in UTC. `ci.yml`'s `deploy-d` calls `deploy-env.yml` after `e2e` with the PR (`refs/pull/<n>/merge`) as lock owner. `pr-unlock.yml` triggers on `closed` and `unlabeled` and calls zerv's `shared-pr-unlock.yml`. `deploy.yml` and the e2e job's site upload go. zerv workflows are pinned to the SHA `ci.yml` already uses.

**Acceptance:**

- [ ] Workflow tests: one job per stage chaining `state-<env>-<stage>` artifacts with 1-day retention and a 7-day final; the lock is taken before the first stage with no wait; `deploy-d` runs after `e2e` with no status functions in its condition; the logical date comes from one job and reaches every stage; `pr-unlock.yml` is the one more workflow with its own trigger; `ci.yml` has no `labeled` trigger; the `contents: write` jobs are exactly the lock, unlock and publish jobs plus bakefile's managed ones.
- [ ] Every step is safe to interrupt and repeat: a cancelled run leaves the PR's lock with the PR and `gh-pages` either old or new.
- [ ] Demo: a PR labelled `deploy-d` deploys `d` stage by stage and the page appears under `/e2e-data-platform-in-a-box/d/`; a second PR labelled `deploy-d` fails at once on the lock, naming the holder; closing the first PR releases it.
- [ ] `bake lint`, `bake test` and `bake foreach test` pass.
