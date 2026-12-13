# 09: Site

Status: needs-triage

Blocked by: 08

**Goal:** Stage 5 as a stub: the public site built from the data, locally.

**Demo:** `bake e2e` runs stage 2 then stage 5; the built site shows the row count and the last logical date.

**Includes:**

- Export `raw.hello` as `exp__hello.parquet` into the `exp` bucket.
- The Astro site (DuckDB-WASM, Observable Plot) per ADR 0008, with a base path so one build serves at the root, `/d/` and `/n/`.
- Node added to the versions file.

**Leaves out:** publishing to `gh-pages` (PR 10).

**Acceptance:**

- [ ] Two runs for consecutive logical dates show row count 1, then 2, and the right last logical date.
- [ ] The same build serves at the root, `/d/` and `/n/`.

**To grill:**

- Port from `backup/p0-foundations`: `consumer/site/`, `undercurrents/platform/stages/site/`, `tests/test_site_stage.py`.
