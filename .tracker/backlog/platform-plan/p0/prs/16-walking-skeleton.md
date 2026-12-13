# 16: Walking skeleton

Status: needs-triage

Blocked by: 03

**Goal:** The thinnest end-to-end run, from a logical date to a deployed site, on the object store alone, so that CI and CD exist before the components that later fill them in.

**Demo:** `bake e2e --logical-date 2026-01-01` writes that day's row and builds a page showing the row count and the last logical date; CI runs the same on every PR, and a PR labelled `deploy-d` publishes the page under `/d/` on Pages.

**Includes:**

- Stage 2 stub, writer only: a small Python job that takes the logical date as input and writes that day's row as Parquet into the `raw` bucket over S3, with `_logical_date`, `_loaded_at` (UTC) and `_source`; a rerun of the same day keeps one row and its original `_loaded_at`. It creates its bucket itself until Terraform core does (PR 04).
- Stage 5 stub: export the rows as `exp__hello.parquet` into the `exp` bucket, and a minimal Astro page (ADR 0008) built from it, with a base path so it serves under `/d/`.
- Root `bake e2e --logical-date`: `up`, then stage 2, then stage 5, in order.
- An e2e job called from `ci.yml` on every PR, on `ubuntu-24.04-arm`: two consecutive logical dates, asserting row count 1 then 2 on the built page. The whole chain runs in one job.
- A deploy job: on a PR labelled `deploy-d`, publish the built page to `gh-pages` under `/d/`.

**Leaves out:**

- Spark, Polaris and Iceberg (PRs 05 to 07): `raw.hello` stays a Parquet file until PR 07 replaces the writer.
- Trino (PR 08): the export reads the Parquet file directly until then.
- DuckDB-WASM and Observable Plot on the page (PR 09).
- `n` and `p`, the env set, env locks, `pr-unlock.yml`, the settings task, one job per stage with state artifacts, and deploys from `main` (PR 10).
- State across days (PR 11): each run starts from the seed.

**Acceptance:**

- [ ] The logical date is an input; nothing reads the wall clock.
- [ ] Two runs for consecutive logical dates show row count 1, then 2, and the right last logical date; rerunning a day leaves the count unchanged.
- [ ] The e2e job passes in CI on a PR with no secrets set.
- [ ] A PR labelled `deploy-d` publishes the page, reachable at the repo's Pages URL under `/d/`.

**To grill:**

- Deploy trigger: `main` holds milestones only, so a push to `main` cannot be the first deploy. Proposed: the `deploy-d` label, created and Pages enabled by hand until the settings task (PR 10); no env lock while one developer deploys.
- Whether e2e on every PR stays affordable once more components join it, or moves behind the label then.
- Stage leaf layout: where the stub stages live (for example `undercurrents/platform/stages/batch/` and `consumer/site/`) so that PRs 07 to 09 replace their insides without moving them.
- How Node is pinned for the site build (mise in CI, or an image in the site leaf's pin file).
- Port from `backup/p0-foundations`: `consumer/site/`, `undercurrents/platform/stages/site/`, `tests/test_site_stage.py`.
