# 02: `bake e2e 2-batch` lands a logical date in `raw`

Status: ready-for-agent

Blocked by: 01

**What to build:** Stage `2-batch` end to end, from `../spec.md` ("Stages and `bake e2e`", "Writer (stage 2 stub)"). A new Python batch ingestion leaf in the producer's ingestion group holds the hello writer: given a logical date, `_loaded_at`, the `raw` bucket name and the S3 endpoint, it writes one Parquet row (`greeting`, `_logical_date`, `_loaded_at`, `_source`) at `hello/_logical_date=YYYY-MM-DD/`, and writes nothing if that day's object exists. The root gets `bake e2e [STAGE] --logical-date YYYY-MM-DD` with a stage list holding `2-batch`: it reads the wall clock once for `_loaded_at`, runs `bake up` only when the core is not running, runs the stage's leaf command with the bucket names it builds, and runs `bake down` (never `--volumes`) only if it ran `bake up`.

**Acceptance:**

- [ ] `bake e2e 2-batch --logical-date 2026-01-01` leaves one object under that day's path in `bkt-d-pay-raw-<suffix>` with the three metadata columns.
- [ ] Rerunning the same logical date leaves one object with its original `_loaded_at`.
- [ ] `bake e2e` without `--logical-date` fails; an unknown stage fails with the list of stage names.
- [ ] With the core already up, `bake e2e` leaves it running; with it down, `bake e2e` starts it and stops it again, keeping the data.
- [ ] No job reads the wall clock; only the entry point does, once.
- [ ] The writer reaches the store over S3 only and fails when its bucket is missing.
- [ ] The leaf is a SubBakebook reached by `bake foreach lint` and `bake foreach test`, and its tests (one write, a rerun, a missing bucket) run against a real store.
- [ ] Root tests cover the stage list and starting and stopping the core only when `bake e2e` started it.
- [ ] The architecture's "Layout", "bake" and "Running end to end" describe the batch ingestion leaf, `bake e2e` and the stage names as built, without stage folders.
- [ ] `bake lint`, `bake test` and `bake foreach test` pass.
