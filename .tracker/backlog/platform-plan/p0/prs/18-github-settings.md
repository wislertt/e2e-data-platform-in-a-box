# 18: GitHub settings

Status: needs-triage

Blocked by: 10

Split out of PR 10's seed on 2026-12-14, and moved after PR 10 so one spec is active at a time. PR 10 makes the labels and Environments it needs by hand; this PR then declares them as code. On 2026-12-23 it shrank to bakefile's `ZervFlowGitHubSettingsSpace` (0.0.132 or later, checked against 0.0.136) in place of a settings task of its own.

**Goal:** The repo's GitHub settings are code, so they never drift by hand, replacing the setup PR 16 and PR 10 made by hand.

**Demo:** Once the settings file is on `main`, the live settings match it.

**Includes:**

- The settings file `ZervFlowGitHubSettingsSpace` writes, applied by the GitHub Settings app. The PR 18 item under "Environments and CI" in `docs/reference/architecture.md` says which settings bakefile fills in and which are hand-written.
- Labels: `deploy-d`, `deploy-n`, `deploy-p`, `pre-release`, and any others the workflows read.
- Rulesets:
    - `main` and `develop` change only through a PR, with no force push, and required checks `lint`, `test` and `e2e`;
    - deletion blocked on `main` and allowed on `develop`, which each milestone deletes and recreates;
    - no ruleset on `gh-pages` or zerv's lock branches, since deploys force-push the one and create and delete the other.
- Squash-only merges (a repo setting, not a ruleset).
- The GitHub Environments `d`, `n`, `p`, `p-approval` and `github-pages`, with the required reviewer on `p-approval`.
- Pages in `gh-pages` branch mode, no custom domain: the one setting that needs code of its own, since the app does not cover it.

**Rules:**

- Install the GitHub Settings app before the file reaches `main`.
- List every label, ruleset and environment to keep: the app deletes the rest.
- The file takes effect only from `main`, so it lands with the P0 milestone (PR 17).
- The Pages code is generic, in `bakelib_next`: every project value is a parameter. It goes through `gh`, is idempotent and has a dry run, with tests against a fake `gh`.

**Acceptance:**

- [ ] Every label, ruleset and environment live on the repo before the file reaches `main` is in the file, or is meant to go.
- [ ] Once the file is on `main`, the labels, rulesets, merge settings and environments match it.
- [ ] The Pages dry run lists changes and changes nothing; after a real run the live Pages setting matches the code, and a second run changes nothing.
