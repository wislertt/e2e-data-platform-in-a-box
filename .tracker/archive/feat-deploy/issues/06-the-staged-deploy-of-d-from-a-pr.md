# 06: The staged deploy of `d` from a PR

Status: resolved

Blocked by: 02, 04

**What to build:** From `../spec.md` ("Workflows"). `deploy-env.yml` (`workflow_call` only) deploys one env for one logical date: the environment lock through zerv's shared lock workflow with no wait, one job per stage on `ubuntu-24.04-arm` (download the previous `state-<env>-<stage>`, `bake handoff load`, `bake e2e <stage>`, `bake handoff save`, upload with 1-day retention; the last stage also uploads `state-<env>-final` with 7-day retention), then `bake publish-site`. A first job in `ci.yml` computes the logical date once, as yesterday in UTC. `ci.yml`'s `deploy-d` calls `deploy-env.yml` after `e2e` with the PR (`refs/pull/<n>/merge`) as lock owner. `pr-unlock.yml` triggers on `closed` and `unlabeled` and calls zerv's `shared-pr-unlock.yml`. `deploy.yml` and the e2e job's site upload go. zerv workflows are pinned to the SHA `ci.yml` already uses.

**Acceptance:**

- [x] Workflow tests: one job per stage chaining `state-<env>-<stage>` artifacts with 1-day retention and a 7-day final; the lock is taken before the first stage with no wait; `deploy-d` runs after `e2e` with no status functions in its condition; the logical date comes from one job and reaches every stage; `pr-unlock.yml` is the one more workflow with its own trigger; `ci.yml` has no `labeled` trigger; the `contents: write` jobs are exactly the lock, unlock and publish jobs plus bakefile's managed ones.
- [x] Every step is safe to interrupt and repeat: a cancelled run leaves the PR's lock with the PR and `gh-pages` either old or new.
- [x] Demo: a PR labelled `deploy-d` deploys `d` stage by stage and the page appears under `/e2e-data-platform-in-a-box/d/`; a second PR labelled `deploy-d` fails at once on the lock, naming the holder; closing the first PR releases it.
- [x] `bake lint`, `bake test` and `bake foreach test` pass.

## Comments

- The Demo box waits for the live run: it needs the branch pushed, a PR labelled `deploy-d`, a second labelled PR, and closing the first. Nothing here was run on GitHub.
- "Safe to interrupt and repeat" is checked by the workflow tests and by reading, not by a cancelled live run: a PR deploy owns the lock as `refs/pull/<n>/merge` and never releases it, so a cancel leaves the lock with the PR; `bake publish-site` is one leased push of an orphan commit, so `gh-pages` is old or new; every upload sets `overwrite: true`, so a rerun of a failed stage replaces its first attempt's artifact.
- The last stage uploads only `state-<env>-final` (7 days), not also a 1-day `state-<env>-5-site`: no job reads the last stage's handoff, so a second copy would only use storage. It also uploads the built site as `site-<env>` (1 day), which the publish job downloads, since publishing runs in its own job with `contents: write`.
- The logical date comes from a new called workflow, `logical-date.yml` (`date -u -d yesterday +%F`), so `cd.yml` in ticket 07 calls the same one. A rerun of failed jobs reuses the first attempt's date, since the `logical-date` job already passed.
- `release-lock` runs only when the caller passes `release_lock: true` (ticket 07's `cd.yml`), with `always()`, and unlocks only when `lock_owner` holds the lock (`fail_if_owner_mismatch: false`), so a `main` deploy that failed on a PR's lock leaves it alone. It needs only `publish`: a skip anywhere in the chain reaches it through `publish`.
- The stage and publish jobs use `environment: ${{ inputs.env }}`. For `p` with a required reviewer that is one approval per job (each stage and publish), not one per deploy; ticket 07 should check that is what the owner wants.
- `pr-unlock.yml` has workflow `permissions: {}` and one job with `contents: write`. zerv's `shared-pr-unlock.yml` reads the labels with `contents: read` only, so after `unlabeled` it falls back to the event's label snapshot, which already lacks the removed label.
- The architecture doc still describes `deploy.yml` and the `site-d` upload; ticket 08 rewrites it as built.
- Demo done on PR #7 ([run 49517362215](https://github.com/wislertt/e2e-data-platform-in-a-box/actions/runs/49517362215)): `d` deployed stage by stage under `/d/`, and closing the PR released its locks ([pr-unlock run 49529575271](https://github.com/wislertt/e2e-data-platform-in-a-box/actions/runs/49529575271)). The owner waived the second-PR lock refusal: it is zerv's `shared-lock.yml` logic, which zerv's own tests cover.
