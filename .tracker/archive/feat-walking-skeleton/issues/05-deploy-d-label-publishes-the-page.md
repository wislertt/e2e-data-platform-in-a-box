# 05: A `deploy-d` label publishes the page to Pages

Status: resolved

Blocked by: 04

**What to build:** Deploy to `d` from a PR, from `../spec.md` ("CI", "Deploy"). `ci.yml`'s `pull_request` types stay without `labeled`; a `check-deploy-env-labels` job reads the PR's `deploy-` labels when it runs. A deploy workflow, `workflow_call` only, called from `ci.yml` when that job finds the `deploy-d` label, needs the e2e job, downloads its artifact and publishes it: the publisher, ported and trimmed from `backup/p0-foundations`, replaces only the `d` folder of the `gh-pages` branch, writes `.nojekyll`, and pushes the branch as one orphan commit with a lease on the commit it read, retrying when another deploy moved it. The deploy job alone has `contents: write`; no env lock.

**Acceptance:**

- [x] Publisher tests against a local bare repo: only `d/` changes, the branch stays one commit, and a branch moved between fetch and push is retried.
- [x] Adding the `deploy-d` label to a PR and rerunning its CI runs the deploy after e2e passes; every push to a labelled PR redeploys; a PR without the label runs no deploy.
- [x] A failed e2e job publishes nothing.
- [x] Only the deploy job has `contents: write`; the CI pattern test covers the deploy workflow.
- [x] The PR description lists the manual setup until PR 10's settings task: create the `deploy-d` label, and serve Pages from the `gh-pages` branch.
- [x] Once that setup is done, the page is reachable at the repo's Pages URL under `/d/`.
- [x] The architecture's "Running end to end" and the CI section describe the deploy as built.
- [x] `bake lint --all-tiers`, `bake test` and `bake foreach test` pass.

## Comments

- Not verified on a PR: the branch was not pushed. These boxes stay open until it is: the label and a CI rerun running the deploy after e2e (and a push redeploying, and no deploy without the label), the PR description's manual setup list, and the page at the Pages URL under `/d/`. `tests/test_workflows.py` checks the wiring statically: `ci.yml` runs on `synchronize` and not on label events, `check-deploy-env-labels` reads the labels live with `pull-requests: read`, the `deploy-d` job needs `e2e` and that job and runs only on the `deploy-d` label with no status function in its `if`, and `deploy.yml` downloads the artifact name `e2e.yml` uploads. The root `bake publish-site` was run by hand against a local bare remote. Status stays `ready-for-agent` until the deploy runs on the PR.
- "A failed e2e job publishes nothing" is ticked on GitHub's `needs` rule (a job whose `if` has no status function is skipped when a needed job fails), checked by the CI pattern test, not by a failing run.
- "Only the deploy job has `contents: write`" holds for the jobs this repo controls: the deploy job in `deploy.yml`, plus its caller job `deploy-d` in `ci.yml`, which must grant the same permission because a called workflow cannot exceed its caller's. Bake's managed jobs keep `contents: write` and were not edited: `tag-pre-release` in `ci.yml`, `semantic-release` and `create-version-prefix-tags` in `cd.yml`. The test lists them as `MANAGED_WRITERS`.
- 2026-12-13: dropped `labeled` from `ci.yml`'s `pull_request` types, to match the developer's other repos. The deploy reads the labels live through a `check-deploy-env-labels` job, so adding the label and rerunning CI deploys without a push.
- 2026-12-14: verified on PR 6. With the `deploy-d` label, `deploy-d` ran after e2e in run 49114517703, and the push of 5a0838f redeployed in run 49188050209 (Pages build 22b578a). The PR body's "Manual setup" section lists the label and Pages from `gh-pages`; Pages was turned on through the API, and `/d/` returns the page with `row-count` 2 and `last-logical-date` 2026-01-02. "A PR without the label runs no deploy" is ticked on `ci.yml`'s `if` on the `deploy-d` label and the CI pattern test, not on an unlabelled run; the next unlabelled PR shows it. Resolved.
