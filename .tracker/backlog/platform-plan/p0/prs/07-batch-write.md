# 07: Batch write

Status: needs-triage

Blocked by: 06

**Goal:** Stage 2 as a stub, write half: Spark appends one row for a business day.

**Demo:** `bake e2e --stage batch` for a business day leaves that day's row in `raw.hello`.

**Includes:**

- The batch stage's Compose profile on the core, and its `bake e2e` entry point taking the business day as input.
- A PySpark job appending one row to `raw.hello`, through Polaris with vended credentials.
- Spark and the Iceberg jars added to the versions file.

**Leaves out:** Trino (PR 08), the site (PR 09).

**Acceptance:**

- [ ] The business day is an input; nothing reads the wall clock.
- [ ] Each row carries `_business_date`, `_loaded_at` (UTC) and `_source`.
- [ ] A rerun of a loaded business day keeps the day's row and its original `_loaded_at`.

**To grill:**

- Fact to check: Spark 4.1 with Polaris (the spike on `prototype/version-matrix` says yes).
- Port from `p0-foundations`: `undercurrents/platform/stages/batch/spark/load_hello.py`.
