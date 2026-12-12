# 07: Stage 2 stub: one business day into `raw.hello`

**What to build:** The batch stage as a stub: `bake e2e` for the batch stage, given a business day, starts its Compose profile on the core, runs a Spark job that appends one row for that day to `raw.hello`, has Trino read it back, and stops. The run uses vended credentials as `sa-spark` and `sa-trino`.

Blocked by: 05

Status: ready-for-agent

- [ ] The business day is an input; nothing reads the wall clock.
- [ ] Each row carries `_business_date`, `_loaded_at` (UTC) and `_source`.
- [ ] Re-running the same business day leaves exactly one row for that day.
- [ ] The stage fails if Trino's read disagrees with what Spark wrote.
- [ ] The stage stops its services when done; the core stays up locally.
