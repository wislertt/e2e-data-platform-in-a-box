# 03: `leaves.yml` and the CI-pattern test

Status: resolved

Blocked by: 01

**What to build:** The CI part of `../spec.md` ("CI"): a `workflow_call` workflow, `leaves.yml`, that runs `bake foreach lint` then `bake foreach test` on `ubuntu-24.04-arm` with an empty `IMAGE_REGISTRY`, called from the "additional jobs" of `ci.yml` and `cd.yml`, on every PR with no path filter. Root `bake test` gains the CI-pattern test.

**Acceptance:**

- [x] `leaves.yml` runs on the PR and on `main`, called from `ci.yml` and `cd.yml`.
- [x] The CI-pattern test checks: only `ci.yml`, `cd.yml`, `semantic-pull-request.yml` and `security.yml` have their own trigger; every other workflow is `workflow_call` only and called from `ci.yml` or `cd.yml`; CI cancels a superseded run; CD never cancels.
- [x] The CI-pattern test fails on a deliberately added workflow with its own trigger.
- [x] The managed `test.yml` and `lint.yml` are unchanged.
- [ ] `bake lint` and `bake test` pass, and the leaves job is green on the PR.

## Comments

- 2026-12-13: Unverified: the leaves job being green on the PR. Nothing was pushed, so no CI run exists yet. Locally, from a leaf with no environment and the root `.venv/bin` first on `PATH` (as in `leaves.yml`), `bake foreach lint` and `bake foreach test` create the leaf environment themselves (the bake launcher runs `uv sync --frozen`) and pass, so `leaves.yml` has no per-leaf sync step.
- 2026-12-13: The maintainer renamed `leaves.yml` to `foreach-lint.yml` and `foreach-test.yml`, split into separate jobs so a lint failure doesn't hide test results, and named them to match the bake command they run.
