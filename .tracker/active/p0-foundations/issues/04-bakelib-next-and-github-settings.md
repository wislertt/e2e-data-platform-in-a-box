# 04: `bakelib_next` and GitHub settings task

**What to build:** A `bakelib_next` package for generic bake code meant to port to bakefile later, with its first module: one `bake` task that creates the repo's GitHub settings (labels including `deploy-d`, `deploy-n`, `deploy-p`, rulesets, Pages in `gh-pages` branch mode, the `d`, `n`, `p` environments, required approval on `p`). Running it twice changes nothing; a dry run lists what it would change.

Blocked by: 01

Status: ready-for-agent

- [ ] `bakelib_next` is a local package in a uv workspace, imported as `bakelib_next`.
- [ ] A lint check fails if `bakelib_next` imports anything from this repo other than `bake` and `bakelib`.
- [ ] Nothing project-specific is hard-coded in `bakelib_next`; the repo's values are passed in from the root bakebook.
- [ ] Tests live inside `bakelib_next` and run against a fake `gh`: dry run output, idempotent second run, creating missing items.
- [ ] Applied to the real repo, the settings match what the task declares.
