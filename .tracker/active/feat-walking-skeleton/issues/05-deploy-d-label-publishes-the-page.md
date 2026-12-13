# 05: A `deploy-d` label publishes the page to Pages

Status: ready-for-agent

Blocked by: 04

**What to build:** Deploy to `d` from a PR, from `../spec.md` ("CI", "Deploy"). `ci.yml`'s `pull_request` types gain `labeled` in its editable workflow keys. A deploy workflow, `workflow_call` only, called from `ci.yml` when the PR carries the `deploy-d` label, needs the e2e job, downloads its artifact and publishes it: the publisher, ported and trimmed from `backup/p0-foundations`, replaces only the `d` folder of the `gh-pages` branch, writes `.nojekyll`, and pushes the branch as one orphan commit with a lease on the commit it read, retrying when another deploy moved it. The deploy job alone has `contents: write`; no env lock.

**Acceptance:**

- [ ] Publisher tests against a local bare repo: only `d/` changes, the branch stays one commit, and a branch moved between fetch and push is retried.
- [ ] Adding the `deploy-d` label to a PR runs the deploy after e2e passes; every push to a labelled PR redeploys; a PR without the label runs no deploy.
- [ ] A failed e2e job publishes nothing.
- [ ] Only the deploy job has `contents: write`; the CI pattern test covers the deploy workflow.
- [ ] The PR description lists the manual setup until PR 10's settings task: create the `deploy-d` label, and serve Pages from the `gh-pages` branch.
- [ ] Once that setup is done, the page is reachable at the repo's Pages URL under `/d/`.
- [ ] The architecture's "Running end to end" and the CI section describe the deploy as built.
- [ ] `bake lint --all-tiers`, `bake test` and `bake foreach test` pass.
