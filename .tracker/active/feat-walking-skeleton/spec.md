# Spec: Walking skeleton (P0 PR 16)

Status: ready-for-agent

Branch: `feat/walking-skeleton`, from `develop`. Absorbs the seed `.tracker/backlog/platform-plan/p0/prs/16-walking-skeleton.md` (grilled 2026-12-13). P0 map: `.tracker/backlog/platform-plan/p0/spec.md`. Architecture: `docs/reference/architecture.md`; reasons in ADR 0003 (ephemeral CI platform), ADR 0004 (staged runs), ADR 0006 (data prefixes) and ADR 0008 (the site).

## Problem Statement

The platform has an object store and nothing else: no job writes data, no page shows it, and CI only lints and tests leaves. Every later P0 PR (catalog, Spark, Trino, the site, deploys, state, the daily schedule) needs an end-to-end run to plug into, and a CI and CD path that already proves it. If the first end-to-end run arrives only with Spark, Polaris and Trino, CI and CD are built under the weight of every heavy component at once, and the first deploy waits until PR 09.

The first pass on `backup/p0-foundations` had a site stage and a Pages publisher, but its stage code sat in `undercurrents/platform/stages/`, mixing producer and consumer jobs into the platform undercurrent, and it reached the end only through the whole core.

## Solution

The thinnest run from a logical date to a deployed page, on the object store alone.

- `bake e2e --logical-date 2026-01-01` brings the core up if needed, runs stage `2-batch` (the hello writer lands that logical date's row in `raw`) and stage `5-site` (the site exports the rows to `exp` and builds a page showing the row count and the last logical date), then stops only what it started. `bake e2e 5-site --logical-date D` runs one stage.
- The writer lives where the real batch ingestion will live, in the producer; the export and the page live in the consumer's site. Each later PR replaces the inside of one of them without moving it: Spark in PR 07, Trino in PR 08, DuckDB-WASM and Plot in PR 09.
- Buckets carry their full names from day one, with the business unit `pay` and a fixed suffix, created by the platform, not by the jobs.
- CI runs the chain on every PR for two consecutive logical dates and checks the page. A PR labelled `deploy-d` publishes the page CI checked under `/d/` on GitHub Pages.

## User Stories

Running end to end

1. As the developer, I want `bake e2e --logical-date D` to run the whole chain for one logical date, so that one command shows the platform working end to end.
2. As the developer, I want `bake e2e` to start the core only when it is not already running, so that it works on a fresh machine and on top of a core I started myself.
3. As the developer, I want `bake e2e` to stop at the end only what it started, so that a core I brought up with `bake up` keeps running for my own work.
4. As the developer, I want `bake e2e` never to delete data, so that a second logical date builds on the first, as a real environment does.
5. As the developer, I want `bake down --volumes` to stay the one explicit reset back to the seed, so that wiping data is always a choice.
6. As the developer, I want `bake e2e 2-batch --logical-date D` or `bake e2e 5-site --logical-date D` to run one stage, so that I can work on one stage without rerunning the other.
7. As the developer, I want an unknown stage name to fail with the list of stage names, so that a typo does not silently run nothing.
8. As the developer, I want the stages to run in their number order, so that the order encodes the platform's spin-up order.
9. As the developer, I want `bake e2e` without `--logical-date` to fail, so that no run ever falls back to today.
10. As the developer, I want `bake e2e` to work in two worktrees side by side, so that the per-worktree Compose project from PR 03 keeps holding.

Logical date and metadata

11. As the developer, I want the logical date passed into every job as input, so that a rerun of the same logical date gives the same result.
12. As the developer, I want `bake e2e`'s entry point to read the wall clock once for `_loaded_at` and pass it in, so that the one allowed clock read stays at the edge.
13. As a reader of `raw`, I want every row to carry `_logical_date`, `_loaded_at` (UTC) and `_source`, so that I can tell which day it belongs to, when it landed and who wrote it.
14. As the developer, I want a rerun of a logical date to leave its row and its original `_loaded_at` unchanged, so that `raw` stays append-only and reruns are safe.

Stage 2: batch ingestion stub

15. As the batch ingestion team, I want the hello writer in the batch ingestion leaf, so that PR 07's Spark job and P1's ECB job join the same leaf.
16. As the batch ingestion team, I want the writer to land one Parquet file per logical date under a `_logical_date=YYYY-MM-DD` path, so that a day is found and skipped by its path alone.
17. As the batch ingestion team, I want the writer to skip the write when the day's file exists, so that a rerun neither duplicates nor rewrites `raw`.
18. As the batch ingestion team, I want the writer to reach the store only over S3, so that it works on any S3 store and stays behind the protocol seam (ADR 0007).
19. As the batch ingestion team, I want the writer to fail when its bucket does not exist, so that a missing platform resource is loud, not papered over.

Stage 5: site stub

20. As the site team, I want the export to read the `raw` rows over S3 and write `exp__hello.parquet` to the `exp` bucket, so that the site only ever builds from data packaged to leave the platform.
21. As the site team, I want the export in the site leaf, so that the site build stays the only writer of `exp`, as its policy says.
22. As the site team, I want the export to use DuckDB, the stack's edge engine, so that PR 09 swaps only its source (Trino) and keeps the rest.
23. As the site team, I want the page to show the row count and the last logical date, so that two runs visibly differ.
24. As the site team, I want the page built with a base path chosen per environment, so that `d` serves under `/d/` and `n` and `p` join later without a code change.
25. As the site team, I want the build to run in the official Node LTS image pinned by tag and digest in the site leaf's pin file, so that local runs and CI build with the same Node.
26. As the site team, I want the build to install from the committed lockfile with `npm ci`, and `engines` to match the image's Node, so that the build is reproducible as in a real site repo.
27. As the site team, I want the page's figures marked with stable test ids, so that a test reads them without depending on the markup around them.

Names and buckets

28. As the platform team, I want every name to carry the business unit code `pay`, so that names already have the place a second business unit would use.
29. As the platform team, I want the business unit and the bucket suffix fixed in committed config, so that names do not change between runs, machines or lost state.
30. As the platform team, I want the buckets named `bkt-<env>-pay-raw-<suffix>` and `bkt-<env>-pay-exp-site-<suffix>`, so that PR 04's Terraform adopts them without a rename.
31. As the platform team, I want the object store leaf's `up` to create the platform's buckets, idempotently, so that jobs only read and write and never provision.
32. As the platform team, I want the bucket names handed to the jobs by the caller, so that a job never builds a name of its own and PR 04 can move the names into Terraform outputs.
33. As the developer, I want a second `bake up` to leave existing buckets alone, so that PR 03's idempotent `up` still holds.

CI

34. As the developer, I want an e2e job on every PR, so that a break in the chain shows on the PR that caused it.
35. As the developer, I want the e2e job to run two consecutive logical dates in one job and check count 1, then 2, and the last logical date, so that CI proves the chain accumulates days.
36. As the developer, I want the e2e job to rerun a logical date and check the count is unchanged, so that CI proves reruns are safe.
37. As the developer, I want the e2e job to pass with no secrets set, so that it runs on any PR, forks included.
38. As the developer, I want the e2e job on `ubuntu-24.04-arm`, so that CI runs the same images as an Apple silicon laptop.
39. As the developer, I want the e2e job to upload the site it built, so that a deploy publishes exactly what CI checked.
40. As the developer, I want the e2e job started from `ci.yml` and defined as a called workflow, so that the CI pattern (only `ci.yml` and `cd.yml` start work) holds and its test passes.

Deploy

41. As the developer, I want a PR labelled `deploy-d` to publish the page under `/d/` on the repo's Pages URL, so that I can show a PR's result live.
42. As the developer, I want a rerun of the PR's CI after adding the label to deploy, so that I do not have to push a commit to deploy.
43. As the developer, I want every push to a labelled PR to redeploy, so that `/d/` follows the PR's latest commit.
44. As the developer, I want the deploy to replace only the `d` folder on the `gh-pages` branch, so that `n` and `p` can live beside it from PR 10.
45. As the developer, I want the deploy to keep `gh-pages` as one commit and retry when another deploy moved it, so that the branch does not grow and two deploys do not lose each other.
46. As the developer, I want the deploy to need the e2e job, so that a page that failed its checks is never published.
47. As the developer, I want the deploy job to be the only job with write access to contents, so that every other job stays read-only.

Docs and tracker

48. As a reader, I want the architecture to describe the stages, `bake e2e`, the business unit and the buckets as built, so that the docs match the code.
49. As a reader, I want the glossary to define the business unit, so that the code `pay` in every name has a meaning.
50. As the developer, I want the P0 table to mark PRs 02 and 03 merged, so that the map shows where P0 stands.
51. As the developer, I want PR 07's seed to carry "move e2e behind a label?" as a question to grill, so that the cost of e2e on every PR is weighed when Spark joins.

## Implementation Decisions

Layout

- A new Python leaf for batch ingestion in the producer's ingestion group holds the hello writer. It is the batch ingestion team's leaf: P1's ECB job joins it, and PR 07 replaces the writer with Spark.
- A new TypeScript leaf for the site in the consumer holds the Astro project, the export step and the site's pin file. It ports and trims the first pass's site from `backup/p0-foundations` (the Astro project only, without DuckDB-WASM and Plot, which are PR 09).
- No stage folders in this PR. The undercurrents hold platform concerns only; producer and consumer jobs live in their own leaves. A stage exists as an entry in the root `bake e2e`'s stage list, naming the leaf commands it runs. Where a stage's Compose profile lives is decided in PR 07, the first stage with services of its own.
- Both new leaves are SubBakebooks listed in the root bakebook, so `bake foreach lint` and `bake foreach test` reach them locally and in CI. A leaf that is not Python gets its own lint and test commands in its own toolchain.

Stages and `bake e2e`

- Stage names are `<number>-<short name>`: `2-batch` and `5-site`, everywhere (command argument, CI step names, docs), with no bare alias. Grafana and Prometheus join `5-site` in P3 without a rename.
- `bake e2e [STAGE] --logical-date YYYY-MM-DD`. Without a stage it runs every stage in number order; with one it runs that stage alone. `--logical-date` is required.
- `2-batch` runs the batch ingestion leaf's write command. `5-site` runs the site leaf's export, then its build.
- The entry point reads the wall clock once, as UTC, for `_loaded_at`, and passes it in with the logical date. No job reads the clock.
- Before the stages, `bake e2e` runs `bake up` unless the core is already running; after them it runs `bake down` (without `--volumes`) only if it ran `bake up`. It never deletes data.
- The caller hands every job its bucket names and the S3 endpoint; jobs build no names.

Names and config

- Business unit: `{code: "pay", name: "payments"}`, fixed in committed config, not an environment variable. The code is 3 lowercase characters starting with a letter.
- In the architecture's naming, `<bu>` replaces `<domain>`: buckets `bkt-<env>-<bu>-<prefix>[-<platform>]-<suffix>`, Kafka topics `<bu>.<source>.<entity>.v<n>`, and the Polaris catalog named by the business unit code.
- One 4-character bucket suffix, fixed in the same config.
- Buckets in this PR: `bkt-<env>-pay-raw-<suffix>` and `bkt-<env>-pay-exp-site-<suffix>`. The name builder and the config live in one place that the root bakebook and PR 04's Terraform read.
- Exports outside the catalog carry `<prefix>__<name>`: `exp__hello.parquet`.

Buckets

- The object store leaf's `up` creates the platform's buckets with plain S3 calls and leaves existing ones alone. This is temporary: Terraform `core` takes it over in PR 04, from the same config.

Writer (stage 2 stub)

- Input: logical date, `_loaded_at`, the `raw` bucket name and the S3 endpoint.
- Output: one row (a greeting, `_logical_date`, `_loaded_at`, `_source`) as one Parquet object at `hello/_logical_date=YYYY-MM-DD/` in the `raw` bucket.
- If an object already exists under that day's path, it writes nothing and succeeds. Reruns keep the original `_loaded_at`.
- It reaches the store over S3 only, with the keys the object store leaf writes to the local AWS config.
- `_source` names the writer as a stub, so PR 07's rows are told apart from it.

Site (stage 5 stub)

- Export: DuckDB's Node package reads every `hello` object in the `raw` bucket over S3 and writes `exp__hello.parquet` to the `exp` bucket. PR 08 and 09 change its source to Trino.
- Build: an Astro page (ADR 0008) built from the export, showing the row count and the last logical date, each in an element with a stable test id. The base path is `/d/` for `d` and `/n/` for `n`, and `/` for `p`, set from `ENV`.
- The build runs in the official `node` image at the active LTS (confirm the version at implementation; expected Node 26), pinned as `name:tag@digest` in the site leaf's pin file and named through `IMAGE_REGISTRY` like every other image. It installs with `npm ci` from the committed lockfile; `engines` matches the image's major version. No Node in mise for this PR.
- The built site lands in a gitignored folder of the site leaf, per Compose project, so two worktrees do not overwrite each other.

CI

- An e2e workflow, `workflow_call` only, called from `ci.yml` as an additional check job. It runs on `ubuntu-24.04-arm`, needs no secrets, runs the root e2e test (two consecutive logical dates, then a rerun) in one job, and uploads the built site as an artifact.
- `ci.yml`'s `pull_request` types stay `opened`, `synchronize` and `reopened`, without `labeled`, as in the developer's other repos. A `check-deploy-env-labels` job reads the PR's `deploy-` labels when it runs, through zerv's `shared-check-pr-labels-with-prefix.yml`, so a rerun after adding a label sees it; the event payload's labels are frozen at the push.
- A deploy workflow, `workflow_call` only, called from `ci.yml` when `check-deploy-env-labels` finds the `deploy-d` label. It needs the e2e job, downloads its artifact and publishes it.
- The repo's CI pattern test is extended for the new workflows.

Deploy

- The publisher replaces only the `d` folder of the `gh-pages` branch, writes `.nojekyll`, and pushes the branch as one orphan commit with a lease on the commit it read, retrying when another deploy moved it. It ports and trims the first pass's publisher.
- The deploy job alone has `contents: write`. No env lock while one developer deploys; PR 10 adds locks, the settings task and deploys from `main`.
- Set up by hand until PR 10's settings task: the `deploy-d` label, and Pages serving from the `gh-pages` branch. The PR description lists both.

Docs and tracker

- The architecture's "Layout", "Naming", "bake" and "Running end to end" sections describe the stages, the leaves, the business unit and the buckets as built; the "folder" in "a stage is named ... everywhere" is dropped.
- The glossary defines **Business unit** (added during the grilling).
- The P0 table marks 02 and 03 merged. `feat-object-store` is complete (every ticket resolved) and moves to `archive/` at the next retro, not by hand.
- PR 07's seed gains the question "move e2e behind a label?".
- The seed is deleted; this spec replaces it.

## Testing Decisions

- A good test drives a module from outside, through its command or its public function, and asserts what a user would see: objects in the store, the page's figures, the published branch. It does not assert calls, file layouts inside a module, or private helpers.
- The highest seam is the one root e2e test: it runs `bake e2e` for 2026-01-01 and 2026-01-02 and reads the built page's test ids (count 1 then 2, last logical date), then reruns 2026-01-02 and checks the count stays 2. It needs Docker and runs in the e2e CI job, not in the quick root `bake test`.
- Batch ingestion leaf: tests against the real object store (as the object store leaf's tests do) for one write, a rerun that keeps the original `_loaded_at`, and a missing bucket that fails.
- Site leaf: tests for the export (rows in `raw` in, one `exp` object out with the same rows) and the base path per environment. The page itself is checked by the root e2e test.
- Object store leaf: its existing tests gain bucket creation on `up` and a second `up` that leaves the buckets unchanged.
- Root bakebook: tests for the stage list (order, an unknown stage fails with the list) and for starting and stopping the core only when `bake e2e` started it.
- Publisher: tests against a local bare repo as the remote: only the `d` folder changes, the branch stays one commit, and a moved branch is retried.
- Prior art: the object store leaf's tests (real store over S3, two worktrees side by side), the root CI pattern test, and the first pass's site, Pages and staged run tests on `backup/p0-foundations`.

## Out of Scope

- Spark, Polaris and Iceberg (PRs 05 to 07): `raw.hello` stays a Parquet file until PR 07 replaces the writer.
- Trino (PR 08): the export reads the Parquet files directly until then.
- DuckDB-WASM and Observable Plot on the page (PR 09).
- Terraform for the buckets (PR 04).
- `n` and `p`, the env set, env locks, `pr-unlock.yml`, the settings task, one CI job per stage with state artifacts, and deploys from `main` (PR 10).
- State across workflow runs (PR 11): every CI run starts from the seed, so the deployed page shows the e2e job's two logical dates.
- Stage Compose profiles and `bake up <stage>` (PR 07).
- `bake measure` (PR 14).

## Further Notes

- Business unit follows the convention of a separate infrastructure repo the developer works in (a `{code, name}` object, a 3-character code in every resource name); only the concept and the format rule are carried over.
- When PR 04 lands, Terraform meets buckets that this PR's `up` already made in local volumes: it imports them or the developer runs `bake down --volumes` once. CI starts empty, so it is unaffected. PR 04 decides.
- Whether e2e stays on every PR once Spark joins is PR 07's question.
