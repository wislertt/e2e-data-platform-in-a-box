# 10: Deploy

Status: needs-triage

Blocked by: 16

**Goal:** The walking skeleton's single e2e job and `deploy-d` (PR 16) grow into the full staged run, deployed to `d`, `n` and `p`, with each env's site on Pages.

**Demo:** A PR labelled `deploy-d` deploys `d` and its site appears under `/d/`; a push to `main` deploys all three.

**Includes:**

- The custom env set `d`, `n`, `p` with one Env Bakebook each.
- The GitHub settings task in `bakelib_next`: labels, rulesets, Pages in `gh-pages` branch mode, environments, approval on `p`; idempotent with a dry run.
- `deploy-env.yml` with the zerv env lock, and `pr-unlock.yml`.
- In CI each stage is one job; the state volumes travel between jobs as an artifact.
- Publishing `n` and `p` to `gh-pages` beside PR 16's `d`.
- The secrets list: every secret the repo will need, by name and purpose. P0 sets none.

**Leaves out:** state across days (PR 11); `p` starts from the seed until then.

**Acceptance:**

- [ ] The settings task is generic; `bake --dry-run github-settings` lists changes, a second run changes nothing.
- [ ] A PR with `deploy-d`, `deploy-n` or `deploy-p` deploys that env and holds its lock; closing or unlabelling releases it; `p` waits for approval.
- [ ] A push to `main` deploys `d`, `n` and `p` from one matrix.
- [ ] `gh-pages` is one orphan commit; each deploy replaces only its env's folder.
- [ ] The secrets list names an optional Docker Hub token; P0 runs with no secrets set.

**To grill:**

- Whether a deploy can run in a CI run that a new push cancels.
- Whether this is too big and the settings task goes first on its own.
- Docker Hub pull limits before the mirror exists in PR 12; move PR 12 earlier if they bite.
- The site's base path. PR 16 builds `d` under `/d/` and `p` under `/`, which fits a custom domain at the Pages root. On `wislertt.github.io/e2e-data-platform-in-a-box/` every absolute link misses the repo folder; PR 16's page only loses its favicon, but PR 09's DuckDB-WASM and Plot assets would 404. Either the base gains the repo name or the settings task sets a custom domain. Decided 2026-12-13: one domain with a folder per env, no subdomain per env, since Pages allows one custom domain per repo.
