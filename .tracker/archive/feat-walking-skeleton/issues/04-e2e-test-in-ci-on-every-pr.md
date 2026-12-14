# 04: E2e test in CI on every PR

Status: resolved

Blocked by: 03

**What to build:** The chain proven on every PR, from `../spec.md` ("CI", "Testing Decisions"). A root e2e test runs `bake e2e` for 2026-01-01 and 2026-01-02, reads the built page's test ids (count 1, then 2, and the last logical date), then reruns 2026-01-02 and checks the count stays 2. It needs Docker and stays out of the quick root `bake test`. An e2e workflow, `workflow_call` only, called from `ci.yml` as an additional check job, runs it in one job on `ubuntu-24.04-arm` with no secrets and uploads the built site as an artifact. PR 07's seed gains "move e2e behind a label?" as a question to grill.

**Acceptance:**

- [x] The e2e test passes locally with Docker running.
- [x] The e2e job passes on the PR with no secrets set.
- [x] The built site is uploaded as an artifact, built with base `/d/`.
- [x] The e2e workflow is `workflow_call` only, and the CI pattern test covers it.
- [x] `.tracker/backlog/platform-plan/p0/prs/07-batch-write.md` lists "move e2e behind a label?" under its questions to grill.
- [x] `CONTRIBUTING.md` says how to run the e2e test locally.
- [x] `bake lint --all-tiers`, `bake test` and `bake foreach test` pass.

## Comments

- The e2e job and its artifact upload are not verified on a PR: the branch was not pushed. `actionlint` (`bake lint --all-tiers`) passes on `.github/workflows/e2e.yml`, and the local e2e test asserts the page's links start with `/d/`. Status stays `ready-for-agent` until the job passes on the PR.
- 2026-12-14: verified on PR 6. The e2e job passed in CI runs 49114517703 and 49188050209 with no secrets set; each uploaded the `site-d` artifact, whose `index.html` links `/d/favicon.svg`. Resolved.
