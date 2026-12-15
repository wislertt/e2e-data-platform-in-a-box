# 18: GitHub settings

Status: needs-triage

Blocked by: 10

Split out of PR 10's seed on 2026-12-14, and moved after PR 10 so one spec is active at a time. PR 10 makes the labels and Environments it needs by hand; this task then declares them as code.

**Goal:** One idempotent `bake github-settings` task, generic code in `bakelib_next`, recreates the repo's GitHub settings so they never drift by hand, replacing the setup PR 16 and PR 10 made by hand.

**Demo:** `bake --dry-run github-settings` lists the changes against the live repo; applying them and running again changes nothing.

**Includes:**

- Labels: `deploy-d`, `deploy-n`, `deploy-p`, `pre-release`, and any others the workflows read.
- Rulesets:
    - `main` and `develop` change only through a PR, with no force push, and required checks `lint`, `test` and `e2e`;
    - deletion blocked on `main` and allowed on `develop`, which each milestone deletes and recreates;
    - no ruleset on `gh-pages` or zerv's lock branches, since deploys force-push the one and create and delete the other.
- Squash-only merges (a repo setting, not a ruleset).
- Pages in `gh-pages` branch mode, no custom domain.
- The GitHub Environments `d`, `n` and `p`, with required approval on `p`.

**Rules:**

- Generic: every project value (branch names, check names, labels, environments, reviewers) is a parameter set in the root `bakefile.py`; no separate settings file.
- Through `gh`, idempotent, with a dry run that lists what it would change.
- Tests live in `bakelib_next` and run against a fake `gh`.

**Acceptance:**

- [ ] `bake --dry-run github-settings` lists changes and changes nothing; a second real run changes nothing.
- [ ] The task names nothing project-specific; the root passes every value.
- [ ] After a real run, the walking skeleton's hand-made label and Pages setting match what the task declares.
