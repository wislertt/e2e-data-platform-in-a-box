# 07: Batch write

Status: needs-triage

Blocked by: 06, 16

**Goal:** Stage 2 write half on the real path: Spark replaces the walking skeleton's Parquet writer (PR 16) and appends one row for a logical date to `raw.hello`.

**Demo:** `bake e2e --stage batch` for a logical date leaves that day's row in `raw.hello`.

**Includes:**

- The batch stage's Compose profile on the core, behind the `bake e2e` entry point PR 16 added.
- A PySpark job appending one row to `raw.hello`, through Polaris with vended credentials.
- Spark and the Iceberg jars pinned in their leaf's pin file.

**Leaves out:** Trino (PR 08), the site (PR 09).

**Acceptance:**

- [ ] The logical date is an input; nothing reads the wall clock.
- [ ] Each row carries `_logical_date`, `_loaded_at` (UTC) and `_source`.
- [ ] A rerun of a loaded logical date keeps the day's row and its original `_loaded_at`.

**To grill:**

- Fact to check: Spark 4.1 with Polaris (the spike on `backup/prototype/version-matrix` says yes).
- Stage naming: stages are `<number>-<short name>` (PR 03); `--stage batch` in the demo is a placeholder until this grill settles how `e2e` picks a stage.
- Port from `backup/p0-foundations`: `undercurrents/platform/stages/batch/spark/load_hello.py`.
- Move e2e behind a label? PR 16 runs the e2e job (`.github/workflows/e2e.yml`) on every PR; weigh its run time once Spark joins the chain.
- Spark or a single-node writer for batch ingest? The ECB rates are about 30 rows a day, so PyIceberg or Polars writing through Polaris would do it without a JVM in CI; Spark stays only if the platform needs to show it or a job with real volume (the replicator's `--scale`) needs it. Findings in `docs/research/batch-language-choice.md`.
- Land the ECB files as received before parsing (P1): store the XML under `ecb/_logical_date=D/` in the raw bucket, then parse it into `raw.ecb_fx_rates`, so a rerun of an old date reparses the stored file instead of fetching again. Still open: the daily file holds only the latest day, so when to fetch the history file.
