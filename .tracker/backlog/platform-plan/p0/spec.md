# Spec: P0 Foundations

Status: needs-triage

Source of every decision: `docs/reference/architecture.md`, with the reasons in `docs/adr/`, and the roadmap in `../notes.md` ("Phases" and "Facts to check at phase start"). PR 02 brought these docs into the repo.

A first pass built all of P0 in one branch, `backup/p0-foundations`, kept on GitHub as the reference. It was too big to review, so P0 restarts from `develop` in small PRs, porting and trimming files from that branch rather than rewriting them.

## PRs

One seed per PR in `prs/`. Each adds about one component, pins only the images its own components start, and ends with a demo. Before a PR starts, `/grill-with-docs` on its seed, then `/to-spec` into `.tracker/active/<branch-slug>/`; the spec absorbs the seed and the seed file is deleted (see `docs/agents/issue-tracker.md`). The table stays as the P0 map. Its rows are in build order; a PR's number is its ID, so a PR added later keeps the next free number.

| PR                       | Adds                                                   | Demo                                             | Blocked by         |
| ------------------------ | ------------------------------------------------------ | ------------------------------------------------ | ------------------ |
| 01 Skeleton (merged)     | bake tooling, CI, tracker, `bakelib_next`              | lint and tests pass in CI                        | none               |
| 02 Docs (merged)         | README, architecture, ADRs, glossary, site research    | the plan reads in the repo                       | 01                 |
| 03 Object store (merged) | RustFS, the component shape, the leaf's pin file       | the object store's tests pass                    | 01                 |
| 16 Walking skeleton      | stub stages 2 and 5, `bake e2e`, e2e in CI, Pages      | `deploy-d` publishes the page under `/d/`        | 03                 |
| 10 Deploy                | env bakebooks, env locks, one job per stage, handoff   | `deploy-d` deploys `d`; `main` deploys all three | 16                 |
| 18 GitHub settings       | the settings task in `bakelib_next`, with a dry run    | a second run changes nothing                     | 10                 |
| 11 State store           | `local` and `github-release` backends                  | `p` resumes from yesterday                       | 10                 |
| 15 Daily schedule        | daily `p` run on `main`'s code                         | a dispatch advances `p` and publishes the site   | 11                 |
| 12 Image upkeep          | GHCR mirror, Renovate, archived-repo check             | Renovate opens a bump PR, the mirror copies it   | 03                 |
| 04 Terraform core        | buckets, state in the store with locking               | a second `bake up` plans nothing                 | 03                 |
| 05 Catalog               | Postgres and Polaris, catalog `pay` (static store key) | a table round-trips through Polaris              | 04                 |
| 06 Scoped credentials    | store IAM and STS, Polaris credential vending          | a write outside the table's location is refused  | 05                 |
| 07 Batch write           | Spark replaces the stage 2 stub writer                 | the day's row is in `raw.hello`                  | 06, 16             |
| 08 Query                 | Trino                                                  | Trino reads the row back                         | 07                 |
| 09 Site                  | export through Trino, DuckDB-WASM and Plot on the site | the site shows row count and last day, locally   | 08                 |
| 13 Backup store          | SeaweedFS adapter, compat job                          | the same conformance tests run on SeaweedFS      | 08                 |
| 14 Measure               | `bake measure`, 8 GB budget                            | a report per P0 stage                            | 09                 |
| 17 P0 milestone          | `develop` squash-merged to `main`, `v0.1.0`            | the real chain deployed to `d`, `n` and `p`      | 09, 12, 13, 14, 15 |

The user stories and decisions below describe P0 as a whole; each PR seed says which part it delivers.

## Problem Statement

I want a public portfolio repo that runs a full batch and streaming data platform for payments in local Docker and in free GitHub Actions. Before any pipeline is worth building, I need the ground under it: a repo that is set up the way I work, a platform skeleton whose versions are proven to work together, a staged run that carries state from one logical date to the next, deploys to `d`, `n` and `p`, and a memory budget that is measured instead of guessed.

Today none of that exists. The tools I planned around have already moved under me (MinIO's community image is gone, Debezium left Docker Hub, `ubuntu-latest` changed its Docker), so I also need the platform to survive a dead component without a rewrite. If P0 is shaky, every later phase inherits the problem: versions that do not fit, stages that do not fit a runner, state that is lost or corrupted, and a public site that shows nothing.

## Solution

P0 delivers a working, deployed skeleton with a tiny but real data flow through it.

- The repo starts from bakefile's conventions: Steering files, the local `.tracker/`, lint, a CI that passes, and the plan split into the repo's own docs (README, architecture, ADRs, glossary), with `../notes.md` as the roadmap.
- A throwaway spike (done, on `backup/prototype/version-matrix`) proved one version matrix: Spark writes an Iceberg table through Polaris onto RustFS with vended credentials, and Trino reads it. Its only output on the main line is the pinned versions, added image by image as each component lands.
- The platform core comes up from one command: the object store, Polaris with its Postgres, Terraform `core`, and the setup steps for store users and Polaris catalog, namespaces, principals and grants.
- A stub chain of two stages runs one logical date: stage 2 appends one row to `raw.hello`, stage 5 builds a site page showing the row count and the last logical date. Run it on two logical dates and the page shows two rows.
- The same staged run works locally and in CI, deploys to `d`, `n` and `p` through PR labels and milestone pushes, and `p` keeps its state across days as a protected release asset.
- The object store is swappable: RustFS is the primary, SeaweedFS the tested backup, both checked by one conformance suite.
- Every stage's Compose profile is measured against the 8 GB budget, so a stage that will not fit a runner is known now, before work goes into it.

The P0 milestone is reached at the cut line: the hello site deployed to `d`, `n` and `p` from a staged run with state carried between two runs.

## User Stories

Repo and ways of working

1. As the developer, I want the repo created public from the first push, so that free Actions and Pages work from day one.
2. As the developer, I want P0 delivered in small PRs, each adding about one component and ending with a demo, the first holding only repo boilerplate (bakefile root bakebook, Factories, lint, pre-commit, a passing CI, a stub README), so that I can review every PR in one sitting.
3. As the developer, I want bakefile's Factories to write the Steering files and the `.tracker/` layout, so that agents working in this repo follow the same conventions as my other repos.
4. As the developer, I want the plan split into the README, an architecture reference, ADRs 0001 to 0008 and a glossary in the second PR, with the backlog notes kept as the roadmap, so that specs and tickets point at repo docs instead of a wiki file.
5. As an agent working in the repo, I want the glossary to hold the domain terms (logical date, payment, data product, sensitive data boundary and the rest), so that I use the project's words in code, tickets and docs.
6. As the developer, I want `main` to hold only milestones, with feature branches merged into `develop`, so that `main`'s history reads as one commit per phase.
7. As the developer, I want `develop` deleted and recreated from `main` after each milestone, so that the two branches never need syncing.
8. As the developer, I want every branch to open a PR straight away, so that CI runs on all work in progress.
9. As the developer, I want bakefile pinned to a release that has every class the root bakebook uses, so that the setup does not depend on unreleased bakefile code.

GitHub settings as code

10. As the developer, I want one idempotent `bake` task to create the labels, rulesets, Pages mode, the `d`, `n` and `p` environments and the approval on `p`, so that the repo's settings can be recreated and never drift by hand.
11. As the developer, I want that task to have a dry run listing what it would change, so that I can review a settings change before applying it.
12. As the developer, I want the settings task written as generic code in `bakelib_next`, so that it can move to bakefile once stable.

`bakelib_next`

13. As the developer, I want `bakelib_next` code to hard-code nothing project-specific, so that it ports to bakefile without edits.
14. Dropped by decision: no lint check guards the `bakelib_next` import boundary; it stays a convention.
15. As the developer, I want `bakelib_next` tests to live inside it, so that they move with the code when it ports.
16. As the developer, I want each Python leaf (the root, `bakelib_next`, each component) to have its own `pyproject.toml`, linked by path sources rather than a uv workspace, so that each leaf could move to its own repo unchanged.

Version spike

17. As the developer, I want a spike on a branch that never merges, so that failed version attempts never reach the main line.
18. As the developer, I want the spike to prove Spark writing one Iceberg table through Polaris onto RustFS with vended credentials, and Trino reading it, so that P1 starts on a matrix known to work.
19. As the developer, I want the spike to try Spark 4.1 first and fall back to 3.5 only with a written reason, so that the repo uses current Spark if it works.
20. As the developer, I want the spike's result to be pinned image and jar versions plus a short note of what failed along the way, so that the decision and its evidence land together.

Images

21. As the developer, I want each component leaf to pin its own images by tag and digest, and the Iceberg jar versions in the leaf that uses them, so that each leaf owns its versions like the repo it stands for.
22. As the developer, I want Compose to read image names from that file through a generated env file, so that local runs and CI pull the same digests.
23. As the developer, I want a mirror job to copy every pinned image, all architectures, to public GHCR, so that a pulled upstream tag or a Docker Hub limit cannot break the daily run.
24. As the developer, I want the mirror to pull only digests not yet on GHCR, anonymously, so that it stays under Docker Hub's limit without any secret.
25. As the developer, I want every job other than the mirror to pull from GHCR with the built-in token, so that no job depends on Docker Hub.
26. As a local user, I want the mirrored images to be public, so that I can pull them without logging in.
27. As the developer, I want Renovate to bump image digests in batched weekly PRs, so that versions stay current without daily noise.
28. As the developer, I want image-heavy jobs pinned to the `ubuntu-24.04-arm` runner and the label bumped by Renovate, so that CI matches my Mac's architecture, has the most free disk, and avoids Docker 29's doubled image disk until I choose to move.

Platform core

29. As the developer, I want one command to bring up the object store, Polaris and its Postgres, so that the core is up locally in one step.
30. As the developer, I want Terraform `core` to create the buckets through the S3 API and the Postgres roles, so that provisioning works on any S3 store.
31. As the developer, I want bucket names to follow the naming convention with the env code and fixed suffix, so that names are realistic and stable across runs.
32. As the developer, I want Terraform state stored in the object store with locking, so that it travels with the store's volume and two runs cannot corrupt it.
33. As the developer, I want store users, policies and STS roles created by an idempotent `bake` step behind the store's adapter, so that store-specific admin APIs stay out of Terraform and out of the rest of the code.
34. As the developer, I want Polaris's catalog `pay`, its six namespaces, the `sa-*` principals and their grants created by an idempotent `bake` step through Polaris's REST API, so that the catalog is set up without a fragile provider.
35. As a pipeline, I want short-lived storage credentials vended by Polaris for my table's location only, so that Polaris grants decide what I can write and SSOT by placement is enforced.

Swappable object store

36. As the developer, I want one setting to choose the object store (RustFS or SeaweedFS), so that swapping a dead component is a config change.
37. As the developer, I want one conformance suite for the S3 contract (buckets, conditional writes, STS, a Polaris write and read, Terraform locking) run against every store option, so that I know exactly what each option supports.
38. As the developer, I want only the primary store to run the daily chain and produce fixtures, so that results stay comparable and deterministic.
39. As the developer, I want the backup store tested weekly and on PRs that touch the platform, so that it is ready when needed without doubling every run.
40. As the developer, I want any backup gap (for example SeaweedFS without working STS) recorded in the README, so that the migration cost is known before a migration.

Stub chain and logical dates

41. As the developer, I want stage 2 as a stub that appends one row for the logical date to `raw.hello` with Spark and reads it back with Trino, so that the chain exercises the real write and read paths.
42. As the developer, I want stage 5 as a stub that builds a site page with the row count and the last logical date, so that the site proves the data flowed through.
43. As the developer, I want each run to take the logical date as input, never the wall clock, so that a run is reproducible.
44. As the developer, I want re-running the same logical date to leave one row for that day, so that loads are idempotent.
45. As the developer, I want `bake` to run the stub jobs directly, without Airflow, so that P0 does not carry an orchestrator with nothing to schedule.
46. As the developer, I want each stage as one Compose profile and one `bake e2e` stage entry point, so that a stage starts, does its work, writes to shared storage and stops.

State

47. As the developer, I want the state (the object store's volume and Polaris's Postgres) carried between stages, locally and in CI, so that stage 5 sees what stage 2 wrote.
48. As the developer, I want a state store with a local backend and a GitHub release backend, with push, pull and reset commands, so that the same state flow works with and without GitHub.
49. As the developer, I want `p` to restore its state, add the logical date and push the state back, so that `p` grows one logical date per run.
50. As the developer, I want `p` to always keep its last 3 state assets and a rollback command, so that a bad run never forces a rebuild from the seed.
51. As the developer, I want `d` and `n` to start from the seed on every deploy in P0, so that they need no state until the replicator arrives in P1.
52. As the developer, I want a run with no state to rebuild from the seed, so that a fresh clone or a reset always works.

Environments and deploys

53. As the developer, I want a `deploy-d`, `deploy-n` or `deploy-p` label on a PR to deploy that PR's code to the environment and hold the zerv env lock until the PR closes or loses the label, so that environments are never deployed by two PRs at once.
54. As the developer, I want a push to `main` to deploy `d`, `n` and `p`, so that every milestone reaches all environments.
55. As the developer, I want the daily schedule to run `p`'s next logical date on `main`'s code from the P0 milestone on, so that the public site advances every day.
56. As a site visitor, I want `p` at the site root and `d` and `n` under `/d/` and `/n/`, so that I can see each environment's state.
57. As a site visitor, I want the page to show the row count and the last logical date, so that I can see the platform runs daily.

Measurement

58. As the developer, I want a measure command that brings up a stage's Compose profile with its real images, idle and with a smoke workload, so that each stage's footprint is known before its pipelines exist.
59. As the developer, I want the measurement written as JSON (peak memory per container, total peak, image disk, duration) and posted to the job summary, so that results are comparable over time and visible in CI.
60. As the developer, I want a stage over 8 GB to fail the job, so that the runner budget is enforced, not just written down.
61. As the developer, I want every stage P0 runs measured, and each later phase to measure its own stage when it builds it, so that a stage that must split is known before its pipelines grow.

Dependency health and secrets

62. As the developer, I want Renovate's abandonment preset on, so that packages with no release for a year are listed on its dashboard.
63. As the developer, I want a weekly task that flags archived upstream repos and opens a `.tracker/` issue, so that a dead dependency is caught before it breaks the daily run.
64. As the developer, I want P0 to need no secrets, so that nothing has to be pasted into GitHub by hand.
65. As the developer, I want every secret the repo will need listed in one place with its purpose, read as environment variables, so that the future Bitwarden integration only fills those variables.

## Implementation Decisions

Repo

- Repo `wislertt/e2e-data-platform-in-a-box`, public, tracker in `.tracker/` (bakefile's local markdown tracker).
- PR order: see "PRs" above. A walking skeleton (PR 16) runs the chain end to end on the object store alone and deploys it; deploys (10), state (11) and the daily schedule (15) build on it, so CI and CD are complete before the components that later fill the stubs in. The P0 milestone (17) comes last. Each PR pins only the images its own components start; the mirror and Renovate come once there are images worth keeping current.
- One leaf, one repo: each Python leaf has its own `pyproject.toml`; the root links them with `[tool.uv.sources]` path sources (`editable = true`), no uv workspace. A component's leaf folder holds its sub bakebook, its Compose service and its tests.
- CI follows one pattern: only `ci.yml` (pull requests) and `cd.yml` (push to `main`, dispatch, schedules) start work, plus `semantic-pull-request.yml` and `security.yml`; every other workflow is `workflow_call` only. CI cancels a superseded run; CD never cancels.
- Branch model: `main` holds milestones only. `develop` branches from `main`; features branch from `develop` and squash-merge into it. At the P0 cut line, `develop` squash-merges into `main` (first real release `v0.1.0`), is deleted and recreated from `main`.
- Root bakebook uses bakefile's Python Space, MetaBakebook, base Factory, local markdown tracker Factory, zerv flow Factory and managed workflows, pinned to bakefile 0.0.105 or later. The managed jobs keep `ubuntu-latest`; image-heavy jobs use `ubuntu-24.04-arm`.
- Env set `d`, `n`, `p` from bakelib's `GcpLandingZoneEnv` preset; the root and every leaf that reads `ENV` has one Env Bakebook per env (run-abc's shape); locally `ENV` defaults to `d` with the local state backend.

`bakelib_next`

- A leaf package at the repo root with its own `pyproject.toml`, imported as `bakelib_next`. Rules: generic only (all project values as parameters); tests inside it; a stable module ports to bakefile as its own PR, then is deleted here and the bakefile pin bumped. By convention, it imports only `bake`, `bakelib` and its own dependencies, never this repo's code; no lint check enforces it.
- P0 modules: the GitHub settings task (labels, rulesets, Pages in `gh-pages` branch mode, environments, approval on `p`; idempotent, dry run) and the archived-repo check.

Version spike

- On `backup/prototype/version-matrix`, never merged. Spark 4.1.4 with Iceberg 1.12.0's 4.1 runtime first, else Spark 3.5.10 with the 3.5 runtime. Polaris 1.9.1 with its Postgres metastore, RustFS, Trino 484 with the REST catalog, OAuth2 and vended credentials.
- Output: the pinned versions (images by digest, Iceberg jars) and a note of what failed. Flink is not in the spike; it is checked at P2 start.

Images

- Each component leaf's pin file is the source for its images; Renovate updates every pin file through one custom regex manager. Each leaf's `up` writes the Compose env file from its own pin file.
- Mirror job: `crane copy` of all architectures to public GHCR, only for digests missing there, pulling from Docker Hub anonymously; runs on changes to any leaf's pin file and weekly. It makes the GHCR packages public.
- Debezium images come from `quay.io` when they arrive in P2.

Platform core

- Compose profiles: a core profile (object store, Polaris, Polaris's Postgres) plus one profile per stage. No Airflow in P0.
- Terraform `core`: buckets through the `hashicorp/aws` provider against the store's S3 endpoint, Postgres roles. S3 backend in the object store: path-style, AWS checks skipped, `use_lockfile` (Terraform 1.10 or later). `bake` creates the state bucket before the first `init`. Every `bake up` plans; `apply` runs only when the plan has changes.
- Buckets: one per data prefix plus `-mart-ml-`, `-log-airflow-`, `-exp-site-` and `tfstate`, named `bkt-<env>-pay-<prefix>[-<platform>]-<suffix>` with a fixed 4-character suffix in config.
- Store adapter: per store, the Compose service, its config fragment and the idempotent IAM step (RustFS through its admin API; SeaweedFS through its IAM config). Chosen by one setting, `OBJECT_STORE`, default `rustfs`.
- Polaris setup step: through the REST API, idempotent; catalog `pay` with each namespace's location in its prefix's bucket; principals `sa-spark`, `sa-trino` (and the rest as later phases need them) with grants per the policy per prefix; credential vending through the store's STS.

Stub chain

- Stage 2 stub: a Spark job appends one row per logical date to `raw.hello` (with `_logical_date`, `_loaded_at`, `_source`), idempotent for a re-run of the same day; Trino reads the table back and the stage fails if the read disagrees.
- Stage 5 stub: an Astro page (ADR 0008) built from an export of `raw.hello` (row count, last logical date), exported as `exp` data and deployed to Pages.
- The logical date is passed in. A missed day is caught up one day at a time on the next run.

State and deploys

- State is the object store's volume and Polaris's Postgres; services are stopped before their volumes are copied. In CI each stage is one job; the volumes travel between jobs as an Actions artifact.
- State store backends `local` (default) and `github-release` (chosen by an env var); commands push, pull, reset and rollback. `p` keeps its last 3 assets in one `state` release.
- `d` and `n` start from the seed; `p` restores, runs the logical date and pushes. Deploy triggers: PR labels with zerv env locks (pattern from my zerv shared workflows), push to `main` for all three, daily schedule for `p` on `main`'s code from the milestone on, weekly schedule for the compat run, dependency check and mirror catch-up.

Measurement

- `bake measure <stage>` samples container stats and disk while the profile runs idle plus a smoke workload; writes one JSON file per stage and a job summary table; fails when the total peak exceeds 8 GB. P0 measures only the stages it runs.

Dependency health and secrets

- Renovate: digests in batched weekly PRs, the runner label through its `github-runners` datasource, `abandonments:recommended` on.
- Weekly archived-repo check over the upstream repos behind every leaf's pin file, opening a `.tracker/` issue per finding.
- No secrets in P0. A committed `fnox.toml` lists every future secret by name and purpose (optional Docker Hub login, Claude key in P4), each optional and pointing at the owner's Bitwarden through bakefile's shipped fnox support; code reads them only as env vars, and a cloner plugs in their own through env vars or a gitignored `fnox.local.toml`. GitHub only ever holds seed secrets.

## Testing Decisions

- A good test drives behaviour from the outside, through the same command a developer or CI runs, and asserts on what a user can observe: table contents read back through Trino, the built site, the measurement file, the state assets. It never asserts on internal calls, file layouts inside Iceberg, or snapshot IDs.
- Seam 1, the staged run (the main acceptance test): `bake e2e` for an environment runs the stub chain for two consecutive logical dates; the test reads the built site and `raw.hello` through Trino and asserts row count 1 then 2, the right last logical date, and one row after re-running the same day. It runs locally and in CI, where the second day starts from the first day's state artifact.
- Seam 2, store conformance: one suite, parameterised by the store setting, covering buckets, conditional writes (a second conditional PUT is refused), STS credentials scoped to one location, a Polaris write and read, and two concurrent Terraform operations blocking each other. RustFS must pass; SeaweedFS results are recorded, and its known gaps are expected failures documented in the README.
- Seam 3, measurement: `bake measure` on each stage profile produces a valid JSON file and fails the job when the peak exceeds the budget (tested once with a deliberately low budget).
- Unit tests through their `bake` commands: the `bakelib_next` settings task and archived-repo check run with a dry run against a fake `gh`; state push, pull, reset and rollback against the local backend, including keeping only the last 3 assets.
- Prior art: bakefile's own tests for Factories and stepped commands (CLI-level tests against a temporary repo) are the model for the `bakelib_next` and `bake` command tests.

## Out of Scope

- Every real pipeline: the Go service and simulator, ECB ingest, dbt layers, Kafka, Debezium, Flink, OpenMetadata, Grafana, ML (P1 to P4).
- Airflow (P1).
- Stage 0, the replicator and the masker; `d` and `n` start from the seed (P1 and P3).
- Flink in the version matrix (checked at P2 start).
- A tested backup for any component other than the object store (decided at each phase's start).
- Fixtures and the determinism test (P1 and P3).
- Reading any secret through Bitwarden in CI (bakefile ships it; wired when a job first reads a secret).
- The history rewrite (revisit at the end of P4).
- Measuring stages 1, 3 and 4, and pinning their images (each phase measures its own stage when it builds it).

## Further Notes

- Facts still open for P0, to settle during the spike or conformance work: GHCR packages pushed by the mirror are public; RustFS and SeaweedFS refuse a second conditional PUT, so Terraform locking works; SeaweedFS STS with its advanced IAM config (one Polaris blog post says it has none); RustFS's admin API for users and policies; Spark 4.1 with Polaris.
- If RustFS fails a must-pass conformance item, swap the primary to SeaweedFS rather than add product-specific workarounds; that is what the swappable design is for.
- `deploy-p` is a speed-up for early work and is removed once things settle; `p`'s state protection does not depend on it.
- The version spike is done: `backup/prototype/version-matrix` (local, never merged) proved the matrix, and its pinned versions reach the main line image by image, starting in PR 03.
