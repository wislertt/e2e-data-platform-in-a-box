# 09: Batch stage stub

**What to build:** Stage 2 as a stub: `bake e2e` for the batch stage, given a business day, starts its Compose profile on the core, runs a Spark job that appends one row for that day to `raw.hello`, has Trino read it back, and stops.

Blocked by: 08

Status: needs-triage

- [ ] The business day is an input; nothing reads the wall clock.
- [ ] Each row carries `_business_date`, `_loaded_at` (UTC) and `_source`.
- [ ] A rerun of a loaded business day keeps the day's row and its original `_loaded_at`.
- [ ] The stage fails if Trino's read disagrees with what Spark wrote.
