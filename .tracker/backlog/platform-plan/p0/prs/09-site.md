# 09: Site

Status: needs-triage

Blocked by: 08

**Goal:** Stage 5 in full: the walking skeleton's page (PR 16) becomes the ADR 0008 site, exported through Trino.

**Demo:** `bake e2e` runs stage 2 then stage 5; the built site shows the row count and the last logical date.

**Includes:**

- The export of `raw.hello` as `exp__hello.parquet` reads through Trino instead of the Parquet file.
- DuckDB-WASM and Observable Plot on the Astro page per ADR 0008, with a base path so one build serves at the root, `/d/` and `/n/`.
- Node pinned in its leaf's pin file.

**Leaves out:** publishing `n` and `p` (PR 10); `d` publishes since PR 16.

**Acceptance:**

- [ ] Two runs for consecutive logical dates show row count 1, then 2, and the right last logical date.
- [ ] The same build serves at the root, `/d/` and `/n/`.

**To grill:**

- Port from `backup/p0-foundations`: `consumer/site/`, `undercurrents/platform/stages/site/`, `tests/test_site_stage.py`.
