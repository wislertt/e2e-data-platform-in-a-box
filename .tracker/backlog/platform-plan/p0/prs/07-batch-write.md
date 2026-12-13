# 07: Batch write

Status: needs-triage

Blocked by: 06

**Goal:** Stage 2 as a stub, write half: Spark appends one row for a logical date.

**Demo:** `bake e2e --stage batch` for a logical date leaves that day's row in `raw.hello`.

**Includes:**

- The batch stage's Compose profile on the core, and its `bake e2e` entry point taking the logical date as input (`--logical-date`).
- A PySpark job appending one row to `raw.hello`, through Polaris with vended credentials.
- Spark and the Iceberg jars added to the versions file.

**Leaves out:** Trino (PR 08), the site (PR 09).

**Acceptance:**

- [ ] The logical date is an input; nothing reads the wall clock.
- [ ] Each row carries `_logical_date`, `_loaded_at` (UTC) and `_source`.
- [ ] A rerun of a loaded logical date keeps the day's row and its original `_loaded_at`.

**To grill:**

- Fact to check: Spark 4.1 with Polaris (the spike on `backup/prototype/version-matrix` says yes).
- Port from `backup/p0-foundations`: `undercurrents/platform/stages/batch/spark/load_hello.py`.
