# 01: Skeleton

Merged into `develop` as squash commit `dc4776c`. Kept as the record of what it delivered.

**What to build:** The repo boilerplate only: a root bakebook on bakefile's Python Space, MetaBakebook, base Factory, local markdown tracker Factory, zerv flow Factory, security workflow Space and pre-commit, the files those write, `ci.yml` and `cd.yml` in the CI pattern with `lint`, `test`, `semantic-pull-request` and `security`, this tracker, a stub README, and the `bakelib_next` leaf with its first patch: `GLOSSARY-MAP.md` only beside a Shared glossary. No platform code, no images, no deploy.

Blocked by: None (can start immediately)

Status: resolved

- [x] bakefile is pinned to 0.0.105 or later; the root `pyproject.toml` has no platform dependency.
- [x] `bake lint --all-tiers` and `bake test` pass locally and in CI.
- [x] Only `ci.yml`, `cd.yml`, `semantic-pull-request.yml` and `security.yml` have their own trigger; every other workflow is `workflow_call` only and runs from `ci.yml` or `cd.yml`.
- [x] CI cancels a superseded run on the same PR; CD never cancels.
- [x] Steering files point only at docs that exist; the architecture and glossary pointers come back in ticket 02.
- [x] `bakelib_next` is its own leaf (`pyproject.toml`, tests inside it); with no Shared glossary bake writes no `GLOSSARY-MAP.md` and keeps the own glossary at the root `GLOSSARY.md`; with one, it moves it beside the Shared glossary in `docs/reference/`. bake creates the file from a starter and lint checks its place, but its content stays out of `bake.lock`.
- [x] The spec and tickets 01 to 15 live under `.tracker/active/p0-foundations/` (true at merge; since moved to `.tracker/backlog/platform-plan/p0/`).
