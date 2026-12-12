# P0 Foundations checklist

Tracks the `/implement-spec` run for [the P0 spec](.tracker/active/p0-foundations/spec.md) on the local branch `p0-foundations`.

## Tickets

- [x] 01 Repo boilerplate
- [x] 02 Plan split into repo docs
- [x] 03 Version spike
- [x] 04 `bakelib_next` and GitHub settings (merged d459548; you still apply it to the real repo: `bake --dry-run github-settings`, then `bake github-settings`)
- [x] 05 Platform core and RustFS conformance
- [x] 06 Image mirror and secrets seam
- [x] 07 Stage 2 stub
- [x] 08 Stage 5 stub and local two-day run
- [x] 09 Staged run in CI deployed to `d` (merged 301300e; 1 of 7 criteria proven locally, the rest after push)
- [x] 10 State store, `p` and `n` (merged 0e52bea; 4 of 6 proven locally, the rest after push)
- [ ] 11 Milestone deploy and daily schedule (needs 10) (after this PR merges; the spec continues)
- [x] 12 SeaweedFS backup option (needs 09) (merged 9097699; 2 of 4 criteria proven locally, the rest after push)
- [x] 13 Stage measurement (needs 09) (merged 0424ccd; 2 of 4 criteria proven locally, the rest after push)
- [x] 14 Renovate and dependency health (merged 2e9fb61)
- [x] 15 Apply P0 decisions: LICENSE, roadmap move, GHCR upstream paths, insert-only `raw`, date and time convention (merged e0fab50)
- [x] 16 Site on Astro with DuckDB-WASM and Observable Plot (merged 70f5926)

## Decisions

- [x] 1. `bakelib_next` import check: none; the boundary stays a convention (drop the lint criterion from ticket 04 and user story 14 in the spec)
- [x] 2. LICENSE: Apache-2.0, same as bakefile
- [x] 3. Roadmap: move `.tracker/backlog/roadmap/notes.md` to `docs/reference/roadmap.md`
- [x] 4. Set the 7 GHCR packages public by hand once after the first mirror run
- [x] 5. GHCR image names: upstream paths instead of keys (drops `IMAGE_REGISTRY=upstream`)
- [x] 6. Re-running a day in `raw`: insert-only instead of replace
- [x] 7. `_loaded_at` from the wall clock, read once in the entry point; add the date and time convention below to `architecture.md` and "UTC calendar day" to the business day glossary entry
- [x] 8. Site tool: Astro with DuckDB-WASM and Observable Plot, switched in P0 (see research/site-tool.md); update the Serving row and add an ADR

## Agreed conventions

Date and time (goes into `architecture.md` beside the metadata columns):

1. `_at` is a timestamp in UTC; `_date` is a calendar day.
2. `<stem>_tz` holds the zone for `<stem>_at`; an entity's own zone is `tz` on its table.
3. Zones are strings with IANA names (`Asia/Bangkok`), never offsets. Native types only, never strings or epoch numbers for times. A source that sends only an offset keeps it as `<stem>_utc_offset_min`.
4. A leading `_` marks platform metadata (`_loaded_at`, `_business_date`, `_source`).
5. A business day is a UTC calendar day; a local cut-off, if ever needed, takes its zone from config.

## Review by path

Suggested order: plan docs, then platform, tooling, CI, tests. Paths are relative to the repo root.

Docs

- [x] `README.md`: setup, run, object store options, migration debt
- [ ] `docs/reference/architecture.md`: the agreed design; check the layout, bake, running end to end and CI sections
- [ ] `docs/reference/roadmap.md`: phases, cut lines and open questions
- [ ] `docs/adr/`: 0001 to 0008
- [ ] `GLOSSARY.md`, `LICENSE`
- [ ] `.tracker/active/p0-foundations/`: `spec.md`, `issues/` (ticket results), `debriefs/`, `research/`

Platform (`undercurrents/`)

- [ ] `undercurrents/platform/images.yaml`, `images.py`, `version-matrix.md`: pinned images, upstreams, mirror
- [ ] `undercurrents/platform/platform.yaml`, `compose.yaml`, `terraform/core/`: buckets, principals, core services
- [ ] `undercurrents/platform/core/`: bring-up, Polaris setup, catalog access, state volumes, measure
- [ ] `undercurrents/platform/stores/`: store protocol, `rustfs/`, `seaweedfs/` (STS role in `iam.json`)
- [ ] `undercurrents/platform/stages/batch/`: stage 2 stub (insert-only raw load)
- [ ] `undercurrents/platform/stages/site/`: stage 5 build and `gh-pages` publish
- [ ] `undercurrents/platform/stages/{streaming,catalog,ai}/`: profiles and smoke workloads for measuring only
- [ ] `undercurrents/security/secrets.yaml`

Site

- [ ] `consumer/site/`: Astro page, DuckDB-WASM, Observable Plot

Tooling

- [ ] `bakefile.py`: root commands (`up`, `down`, `e2e`, `state`, `measure`, `mirror-images` and others)
- [ ] `bakelib_next/`: generic code for bakefile (GitHub settings, state store, archived-repo check, `gh` wrapper)
- [ ] `pyproject.toml`, `mise.toml`, `.pre-commit-config.yaml`

CI (`.github/`)

- [ ] `workflows/deploy-env.yml`, `pr-unlock.yml`: staged run per job, env lock, deploy to `d`, `n`, `p`
- [ ] `workflows/mirror-images.yml`, `measure-stages.yml`, `compat.yml`, `dependency-health.yml`: `workflow_call` only, run from `ci.yml` and `cd.yml`
- [ ] `renovate.json5`
- [ ] `workflows/ci.yml`, `cd.yml`, `lint.yml`, `test.yml`, `semantic-pull-request.yml`, `security.yml`: mostly managed by bakefile; only `ci.yml`, `cd.yml`, `pr-unlock.yml`, `semantic-pull-request.yml` and `security.yml` have their own trigger

Tests (`tests/`)

- [ ] `tests/test_*.py`: unit tests
- [ ] `tests/conformance/`: object store conformance (12 checks)
- [ ] `tests/e2e/`: staged run, batch stage, `p` state, measure

Skim only (generated or boilerplate): `AGENTS.md`, `.claude/CLAUDE.md`, `CODING_STANDARDS.md`, `CONTRIBUTING.md`, `docs/agents/`, `GLOSSARY-MAP.md`, `bake.lock`, `uv.lock`, `consumer/site/package-lock.json`, `.releaserc.mjs`, `oxfmt.config.ts`

## For review

- [ ] Ticket 08 stopgaps: `sa-site` reads `raw`; export runs on the host (pyiceberg and pyarrow are runtime deps); the test reads through pyiceberg, not Trino; no PII check before `exp` writes; empty `consumer/site/build/` left after teardown
- [ ] ADR 0001 and 0002 lack reasons for rejected options; 0003's were worked out after the fact
- [ ] Push spike branch `prototype/version-matrix` (the ticket asks for it)
- [ ] Missing debriefs for tickets 01, 03 and 06
- [ ] agent-home `working` branch: staged wiki changes waiting for a commit
- [ ] `LICENSE` copyright line: bakefile has only the Apache placeholder; add a real line or a NOTICE file?
- [ ] Ticket 14 after push: install the Renovate app; allow Actions to create PRs; weekly runs start once the workflow is on the default branch; Renovate holds minor and major tags for a dashboard tick (Spark 4.3 would break the Iceberg jar)
- [ ] Ticket 16 gaps: Renovate and the archived-repo check skip the site's npm packages; nothing formats or type-checks `.astro` and `.mjs`; `spec.md` line 167 still says "an Evidence page"; about 34 MB of DuckDB `.wasm` per built site (three copies on `gh-pages`)
- [ ] Ticket 09 after push: `deploy-d` label exists; workflow token may grant `contents: write` and `packages: read`; Pages from `gh-pages` once it exists (rerun `bake github-settings`). Choices: a new label takes effect on the next push or a rerun; a second `deploy-d` PR waits up to 1 h then fails; CI uses today's UTC date; `d` final state kept 1 day, not 7 as `architecture.md` says
- [ ] Ticket 10 after push: run `bake github-settings` so `n`, `p` and `p`'s approval exist; the `state` release is a prerelease made on the first `p` push. Choices: store lives in `bakelib_next`; rollback deletes newer snapshots; `stage-site` has `contents: write` for every env
- [ ] Ticket 12 after push: mirror SeaweedFS, set the `chrislusf/seaweedfs` GHCR package public; confirm `compat.yml` runs on a platform PR and on Monday. Choices: STS needs a named role `polaris-vending` in `iam.json` (committed local-only signing key)
- [ ] Ticket 13 after push: mirror the 11 new images and set each package public; `measure-stages.yml` uploads five measurements; rerun measure jobs if they start before the mirror finishes. Local peaks 1.1 to 3.8 GB, all under 8 GB; the AI stage has no Ollama model yet, so P4 re-measures it. Choices: Apicurio stands in as schema registry; Feast from quay.io (Docker Hub is amd64 only); Prometheus and Grafana added to stage 5
- [ ] Docker: the `aiclient2api` container, its image and volume disappeared between 14:06 and 14:47; cause unknown, may need recreating
- [ ] Review fixes to check: no run is cancelled (`ci.yml` and `cd.yml` each one concurrency group without cancel; one `deploy` matrix job per caller); `compat.yml` adds RustFS conformance and runs only the stub chain on SeaweedFS; `measure-stages.yml` weekly or by hand only, with an idle phase; Trino read through the `trino` client (its `lz4` dependency builds from source on Python 3.15)
- [ ] CI pattern (after PR #1 opened): every PR and `main` run mirrors first, then compat and deploy; `cd.yml` deploys `d`, `n`, `p` on a push to `main` and dispatch, and its Monday schedule runs compat, mirror, measure and dependency health (the daily `p` run is still ticket 11); zerv workflows bumped to v0.8.51
- [ ] `security.yml` (bakefile managed): local Trivy finds 3 MEDIUM CVEs in `css-what` 7.0.0 under `svgo` and `css-select` in `consumer/site/package-lock.json`; the fix is 8.1.0, outside their `^7` range, so the first run fails until we decide
- [ ] GHCR: after the first mirror run, set the new upstream-path packages (such as `.../apache/polaris`) public once

## Later phases

- [ ] Ticket 09: keep `gh-pages` as one orphan commit; each deploy replaces only its env's folder (root, `/d/`, `/n/`) and CI force-pushes (agreed; deploy branch only, never a code branch)
- [ ] P1: fixtures as assets of a `fixtures` release with a committed manifest (name, sha256), cached in a gitignored folder; no data files in git, enforced by `check-added-large-files` and a block on `*.parquet`, `*.duckdb`; `architecture.md` and the roadmap already updated in 15; each stage still runs alone on its fixture (ADR 0004)
- [x] P1: add time zone facts to the roadmap notes, done in 15 (ECB Frankfurt dates and publish time vs the daily run, late data by UTC `created_at`, scaler jitter within the UTC day, local-time fraud features need merchant and customer `tz`, SCD2 boundary test, `dim.date` on UTC days)

- [ ] Follow-up: move the code to the one-leaf-one-repo layout (principle in `architecture.md` Layout, written now): each Python leaf its own project with a path source and lock, no uv workspace; `undercurrents/platform/` keeps only Terraform, Compose and YAML; a data-kit style package with extras (client, admin, bake); stage jobs move to their owning team's folder; a SubBakebook per leaf. Open: check Terraform providers for Polaris and store IAM; fold `producer/3-serving/semantic/` into `dbt/`?

## After all tickets

- [x] Full suite on the tip: skipped by choice; CI covers it (`compat.yml` runs conformance and e2e on every PR, `deploy-env.yml` runs the staged run); tickets 12 and 13 passed them on their branches

- [x] `code-review` on `p0-foundations` and fix the findings (merged 194b803, debrief 464fbac; deferred to the leaf-repo follow-up: two stage enums, `Platform` split, env and day types)
- [x] Resolve the tickets (all but 11, in 194b803)
- [x] Clean up worktrees under `../../tmp/e2e-p0-worktrees/` (`prototype/version-matrix` kept, unpushed)
- [x] PR to `develop`: wislertt/e2e-data-platform-in-a-box#1
