# Architecture

What exists today comes from four PRs. P0 PR 01 built the repo skeleton, with bake tooling, CI, the tracker and `bakelib_next`. P0 PR 03 built the object store with its pinned images, started and stopped by `bake up` and `bake down`. P0 PR 16 built the business unit config with the platform's buckets that `bake up` creates, the batch ingestion leaf's hello writer, the site leaf's export and page, `bake e2e` with stages `2-batch` and `5-site`, and the e2e CI job. P0 PR 10 built the deploys: one Env Bakebook per environment, the site under the repo's Pages prefix, `bake handoff save` and `load`, the staged deploy of `d`, `n` and `p` under the environment lock from a PR label or a push to `main`, and the secrets list in `fnox.toml`. Everything else on this page is the agreed design, not code yet; each section names the phase (P0 to P4) or the P0 PR that builds it.

How the platform is built: each part, its role and the alternatives rejected for it. The [roadmap](roadmap.md) holds the phases and their cut lines, the [ADRs](../adr/) hold the reasons behind the decisions that are hard to reverse, and the [glossary](../../GLOSSARY.md) holds the domain terms. Planned `bake` commands below are design vocabulary: the PR that builds each one names it the same way.

## Constraints

- Local Docker only, no real cloud. GitHub's free services count as the cloud: Actions, Pages, GHCR, Releases.
- Nothing runs 24/7.
- In-demand tools first, heavy is fine, free or local only.
- Everything works locally without GitHub.

## Data

Built in P1 (the Go service, the simulator and ECB rates) and P2 (the market feed).

| Source                                      | Kind                        | Notes                                                                                 |
| ------------------------------------------- | --------------------------- | ------------------------------------------------------------------------------------- |
| Go payments service plus simulator          | synthetic, OLTP in Postgres | fixed seed, plants labelled fraud, follows the scenario calendar                      |
| ECB euro FX reference rates                 | real, batch                 | free, no key, daily on TARGET business days, `eurofxref-daily.xml` and `-hist.xml`    |
| Coinbase public WebSocket (`market_trades`) | real, streaming             | no key, 8 unauthenticated messages per second per IP; Kraken WebSocket v2 as fallback |

- Synthetic multi-currency payments convert with the real ECB rates (see "FX conversion").
- The market feed is an external feed: when Coinbase and Kraken are both unreachable, the run marks the source degraded and stays green. All streaming tests use the CDC stream, which the repo controls.
- The public site shows no price data from the market feed, only pipeline performance (events per second, lag, latency, freshness), until the Coinbase and Kraken market data terms are read and allow more. Raw trades exist only inside a run.

### FX conversion

Built in P1.

- A payment converts at the latest ECB reference rate published on or before its logical date. On a day that is not a TARGET business day (a weekend or a TARGET holiday) that is the previous business day's rate.
- The rate's own date is stored beside the converted amount, so a reader sees which rate was used.
- Converted amounts are for reporting only. The ECB publishes its reference rates "for information purposes only", and card networks that offer ECB-based conversion return the last published rate in the same way.
- No restatement: a converted amount is never recomputed when a later rate arrives.

### Scenario calendar

Built in P3. The simulator plans dated scenarios. The daily `p` run meets them in calendar order, and the e2e tests can force any one. Each has a test of its expected outcome.

| Scenario                                                   | Expected outcome                                                                                                  |
| ---------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| Schema evolution (planned migration, e.g. add `device_id`) | flows through CDC, schema registry (BACKWARD), Iceberg schema evolution and dbt contracts; consumers keep working |
| Breaking schema drift (type change, dropped column)        | caught: registry rejects it, contract check fails, OpenMetadata flags the change, the day is quarantined          |
| Late data                                                  | lands in the right logical date, no double counting                                                               |
| Duplicates                                                 | deduplicated, idempotent loads                                                                                    |
| External feed outage                                       | source shown degraded, run stays green                                                                            |
| Merchant re-categorised                                    | `dim.merchant` gets a new SCD2 row; reports show each payment under the category valid at payment time            |
| Fraud ring                                                 | caught by rules and/or model, compared against labels                                                             |
| Feature drift                                              | Evidently report flags it                                                                                         |

## Layout

Planned: each folder below arrives with the first PR that puts a component in it. Today the root holds the root bakebook, the `bakelib_next/` leaf, one leaf under `undercurrents/platform/`: `object-store/` (one subfolder per option, and its own pin file), one under `producer/1-ingestion/`: `batch-ingest/` (the hello writer, a stub for stage `2-batch`), and one under `consumer/`: `site/` (the export and the Astro page, a stub for stage `5-site`).

The top level splits by ownership, using the lifecycle and undercurrents of _Fundamentals of Data Engineering_ (Reis and Housley): generation, producer, consumer and undercurrents, as the [glossary](../../GLOSSARY.md) defines them.

Each leaf folder stands for one repo in a real data platform: one owning team, one toolchain, its own sub bakebook, its own tests and its own image pins. No leaf exists only to hold other leaves' pins, as no real repo does. The folders above the leaves only group repos by ownership, like teams in a GitHub org. Versioning and release stay one process for the whole repo.

- A Python leaf is its own project, with its own `pyproject.toml`, lockfile and environment; there is no uv workspace. `bakelib_next/` already works this way.
- It uses another leaf's code only as a declared dependency, through a path source under `[tool.uv.sources]`, for example `data-kit = { path = "../data-kit", editable = true }`. Never through `sys.path`, `pythonpath` or a relative import.
- Leaves that are not Python depend on each other only through data contracts (tables, topics, APIs).
- A leaf that is not Python still has a `bakefile.py`, with no `pyproject.toml`: bake runs it in the root's environment, and its commands run the leaf's own toolchain in that toolchain's pinned image. `consumer/site/` runs `npm` in the official Node image, so no Node goes into `mise.toml`.

No numbers at the top level. Inside `producer/`, numbers give the real order (ingestion, transformation, serving), which alphabetical sorting would scramble. A `storage/` folder is added only when it has content of its own: buckets and topics are Terraform in the platform (see "Platform config"), and table definitions live with the job that writes them.

Data contracts sit at the two boundaries: generation to producer (CDC and event contracts) and producer to consumer (data product contracts).

One language per component, each where it fits best; the README has a "why this language here" table.

```
consumer/
   ml/                     Python: Flyte workflows, fraud model training, scoring service, Evidently drift, LanceDB embeddings
   site/                   TypeScript: Astro static site, DuckDB-WASM in-browser SQL, Observable Plot charts (exists: the export and the page stub)
   text2sql/               Python: Text-to-SQL eval harness
generation/
   payments-service/       Go: payments API (create, refund, settle) on Postgres, OpenTelemetry, simulator, scenario calendar
producer/
   1-ingestion/
      batch-ingest/        Python: Spark, ECB to raw Iceberg (exists: the hello writer stub)
      cdc/                 Debezium connector config, schema registry
      market-connectors/   Java (Gradle): Coinbase/Kraken WebSocket to Kafka
   2-transformation/
      dbt/                 SQL: dbt on Trino (stg, int, dim, fact, mart; Kimball with SCD2 snapshots), unit tests on DuckDB
      streaming/           SQL + Java (Gradle): Flink SQL fraud rules (MATCH_RECOGNIZE); DataStream card features (keyed state, timers, watermarks, side outputs, exactly-once into Iceberg)
   3-serving/
      features/            Python: Feast feature definitions (offline Iceberg, online Redis)
      mcp/                 Python: MCP server over metrics, lineage, freshness
      semantic/            metric definitions (dbt MetricFlow)
undercurrents/
   data-management/        contracts (datacontract-cli), GX suites, OpenMetadata config
   env-data/               Python: replicator and masker (p to n, p to d), scale and rate knobs
   observability/          Grafana dashboards, alerts, DLQ monitors
   orchestration/          Python: Airflow 3 DAGs
   platform/               HCL + YAML: Compose profiles, Terraform projects core/, streaming/, observability/, one leaf per component
bakelib_next/              Python: generic bake code meant to port to bakefile's bakelib (exists)
```

- Flyte lives with the ML team in `consumer/`, folder `ml/`; Airflow in `undercurrents/` drives the platform.
- The scoring service closes a loop: the Go service in `generation/` calls it at payment time.
- Spin-up order: platform, generation, producer 1, 2, 3, consumer. The stage numbers of `bake e2e` encode it.
- A stage has no folder. Each producer or consumer job lives in its owner's leaf, and a stage is an entry in the root `bake e2e`'s stage list that names the leaf commands it runs. Where a stage's Compose profile lives is decided in PR 07, the first stage with services of its own.
- Security has no folder: the secrets list is the root `fnox.toml` (see "Secrets"), and CI scanning is the managed security workflow. The rest has no home yet: pinned actions, secrets in GitHub Environments, PII tags in OpenMetadata, the masker and its boundary test.

Languages: Go, Java, Python, TypeScript, SQL, HCL. Rejected: Scala (fading for Spark, removed from Flink 2.0's APIs); Rust (absent from data engineering postings, and Java covers the connector).

## Stack by lifecycle stage

Each row is built in the phase or PR that first needs it: storage in P0 PR 03, the catalog in PR 05, Spark and Trino in PRs 07 and 08, serving in PR 09, the rest from P1 on.

| Stage                                      | Pick                                                                                                 | Rejected alternatives                                                        |
| ------------------------------------------ | ---------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------- |
| Source                                     | Go service plus Postgres                                                                             | Python script writing rows                                                   |
| CDC and messaging                          | Apache Kafka (KRaft), Kafka Connect plus Debezium (`quay.io` images), schema registry (Avro)         | Redpanda (lighter, less keyword value)                                       |
| Storage                                    | RustFS (S3 API, STS); SeaweedFS as the tested backup                                                 | MinIO (community edition archived), Garage (no STS), Ceph RGW (heavy)        |
| Table format                               | Apache Iceberg                                                                                       | Delta (stretch), Hudi, Paimon, DuckLake                                      |
| Catalog                                    | Apache Polaris (Iceberg REST)                                                                        | Lakekeeper, Nessie, Unity Catalog OSS                                        |
| Batch compute                              | Spark                                                                                                | Polars/DuckDB, Daft/Ray                                                      |
| Stream compute                             | Flink (SQL and Java DataStream)                                                                      | Spark Structured Streaming, RisingWave, Kafka Streams                        |
| Warehouse engine (the BigQuery equivalent) | Trino over Iceberg                                                                                   | StarRocks, Spark SQL                                                         |
| Edge engine                                | DuckDB: site, in-browser SQL, fast dbt tests                                                         |                                                                              |
| Transform                                  | dbt                                                                                                  | SQLMesh                                                                      |
| Semantic layer                             | dbt MetricFlow, if its licence and Trino support check out                                           | Cube Core (fallback)                                                         |
| Orchestration                              | Airflow 3 for the platform; Flyte for the AI/ML layer, triggered by Airflow when facts are published | Dagster (Prefect agreed to acquire it, July 2026), Prefect, Kestra, Temporal |
| Feature store                              | Feast: Iceberg offline store, Redis online store                                                     | Hopsworks                                                                    |
| Catalog and lineage                        | OpenMetadata (OpenLineage in, glossary, PII tags, profiler, MCP)                                     | DataHub (8 containers), Marquez (last release 2024-10)                       |
| Observability                              | OpenTelemetry, Prometheus, Grafana                                                                   |                                                                              |
| Platform config                            | Terraform (AWS provider for buckets, Kafka, PostgreSQL, Grafana providers)                           | OpenTofu (cheap to switch later)                                             |
| Serving                                    | Astro static site with DuckDB-WASM and Observable Plot, on GitHub Pages ([ADR 0008][adr-0008])       | Evidence (classic Evidence froze in February 2026), Observable Framework     |

### Version matrix

Proved by the version spike on `backup/prototype/version-matrix` (a branch that never merges): Spark wrote one Iceberg table through Polaris onto RustFS with vended credentials, and Trino read it back. Each P0 PR pins only the images its own components start, by tag and digest, in its component leaf's pin file (from PR 03); the rest are confirmed at each phase start.

| Component    | Version                                                 |
| ------------ | ------------------------------------------------------- |
| Polaris      | 1.9.1, Postgres JDBC metastore                          |
| Iceberg      | 1.12.0 (Spark runtimes 3.5 to 4.1, Flink 1.20 to 2.3)   |
| Spark        | 4.1.4, falling back to 3.5.10 (the Polaris guide's)     |
| Trino        | 484 (REST catalog, OAuth2, vended credentials)          |
| Flink        | 2.3.1 with the 2.3 Iceberg runtime, checked at P2 start |
| Kafka        | 4.4.0, KRaft                                            |
| Debezium     | 3.7.1 from `quay.io` (Docker Hub stopped at 3.0.0)      |
| Airflow      | 3.4.1                                                   |
| OpenMetadata | 2.1.x                                                   |
| Object store | RustFS 1.0.7; backup SeaweedFS 4.57                     |
| Terraform    | 1.10 or later (S3 backend locking with `use_lockfile`)  |

## Platform config

Terraform `core` is built in P0 PR 04 (buckets) and PR 05 (Postgres roles); the streaming project in P2; the observability project in P3.

Until PR 04, the object store leaf's `up` creates the platform's buckets for the current `ENV` with plain S3 calls, and leaves existing buckets and their objects alone (P0 PR 16). The buckets it creates, the business unit and the bucket suffix are in one committed config, `undercurrents/platform/object-store/src/object_store/platform.yaml`, and one name builder in the same package (`object_store.naming`) turns them into names. PR 04 moves the bucket creation to Terraform `core`, which reads the same config.

Compose starts the containers; Terraform creates what lives inside them once they are up.

| Project                            | Applied in                  | Creates                                                                                                                               |
| ---------------------------------- | --------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| `platform/terraform/core`          | every stage, before its own | buckets (the `hashicorp/aws` provider against the store's S3 endpoint, so any S3 store works); Postgres roles for Airflow and Polaris |
| `platform/terraform/streaming`     | stage 1                     | Kafka topics, DLQ topics and ACLs; OLTP Postgres roles, Debezium's replication role                                                   |
| `platform/terraform/observability` | stage 5                     | Grafana data sources, dashboards and alerts                                                                                           |
| none                               | stages 2, 3, 4              | Spark and dbt create their own tables; nothing else to provision                                                                      |

- Not in Terraform, as idempotent `bake` steps: store users, policies and STS roles (PR 06; store-specific, behind the object store's adapter: RustFS's admin API, SeaweedFS's IAM config), and Polaris's catalog, namespaces, principals and grants (PR 05; through its REST API, because Apache's Terraform provider has no release yet and the one community provider is too young for the daily run).
- One project per stage, each with its own state, so a stage only plans what its services own. A single project would try to recreate Kafka topics during the batch stage, with no Kafka running. No `-target`.
- State lives in the object store through the S3 backend (`bkt-<env>-pay-tfstate-<suffix>`, path-style, AWS checks skipped, locking with `use_lockfile`), so it travels with the store's volume: stage handoff, `--from p` and fixtures carry it without extra steps. `bake` creates the state bucket with one CLI call before the first `init`.
- Every `bake up` plans, and `apply` runs only when the plan has changes. Kafka is not carried between runs, so the streaming project recreates its topics each run.
- No folder per environment: `d`, `n` and `p` have the same resources and differ in data volume and stages, which `bake` sets. Each environment's state is already separate (its own object store). If a real difference appears, it becomes a variable with `d.tfvars`, `n.tfvars`, `p.tfvars` chosen by `ENV`.

## Naming

Built with each resource: buckets in P0 PR 16 (created by the object store leaf's `up`, moved to Terraform in PR 04), the catalog, namespaces and principals in PRs 05 and 06, topics in P2, Grafana folders in P3.

Infrastructure names follow `<resource-type>-<env-code>-<description>` from Google's Security Foundations Blueprint. Names used inside SQL or Kafka follow that system's own convention instead, as real platforms do, so identifiers need no quoting.

| Resource                           | Pattern                                         | Example                                                                      |
| ---------------------------------- | ----------------------------------------------- | ---------------------------------------------------------------------------- |
| Bucket                             | `bkt-<env>-<bu>-<prefix>[-<platform>]-<suffix>` | `bkt-p-pay-raw-k3f9`, `bkt-p-pay-log-airflow-k3f9`, `bkt-d-pay-tfstate-k3f9` |
| Store user, Polaris principal      | `sa-<description>`                              | `sa-spark`, `sa-trino`                                                       |
| Postgres role                      | `sa_<description>`                              | `sa_debezium`, `sa_airflow`                                                  |
| Kafka topic                        | `<bu>.<source>.<entity>.v<n>`                   | `pay.cdc.transactions.v1`, `pay.cdc.transactions.v1.dlq`                     |
| Polaris catalog, Iceberg namespace | business unit code, data prefix                 | `pay`; `raw`, `int`, `stg`, `fact`, `dim`, `mart`                            |
| Iceberg table                      | `<prefix>.<name>` (see "Data prefixes")         | `raw.oltp_payments`, `fact.payment`, `dim.card`                              |
| Grafana folder                     | readable title                                  | `Payments Streaming`                                                         |

- `<bu>` is the code of the business unit ([glossary](../../GLOSSARY.md)), fixed in the platform config with its name: `pay` (payments). The code is 3 lowercase characters starting with a letter.
- P0 PR 16 creates two buckets: `bkt-<env>-pay-raw-<suffix>` and `bkt-<env>-pay-exp-site-<suffix>`.
- The env code is in bucket names only. Catalog, namespace and topic names stay the same in every environment, so dbt models and Flink jobs need no per-environment names.
- The 4-character suffix is fixed in the platform config, not Terraform's `random_id`: a random suffix would change if state were lost and would break fixtures and the determinism test.
- Env codes in bucket names are possible because no environment copies another's files (see "Environment data").

## Data prefixes

The six namespaces arrive in P0 PR 05 and the first table, `raw.hello`, in PR 07; the domain tables from P1 on. The decision and its reasons are in [ADR 0006](../adr/0006-data-prefixes-on-every-surface.md). Medallion (bronze, silver, gold) stays as the concept in docs and diagrams; every name uses one closed set of data prefixes.

| Prefix | Medallion      | What it holds                                             | SSOT | Rebuildable  |
| ------ | -------------- | --------------------------------------------------------- | ---- | ------------ |
| `raw`  | bronze         | data as landed: append-only, never rewritten              | no   | no           |
| `int`  | between layers | intermediate working data, audit builds, quarantined rows | no   | yes, expires |
| `stg`  | silver         | conformed per source entity: typed, deduped, 3NF          | yes  | from `raw`   |
| `fact` | gold           | Kimball facts, one stated grain each                      | yes  | from `stg`   |
| `dim`  | gold           | Kimball dimensions, SCD2 where history matters            | yes  | from `stg`   |
| `mart` | gold           | derived, ready to use: wide tables, features, site tables | no   | yes          |
| `log`  | none           | ops logs (Airflow, services)                              | no   | not needed   |
| `exp`  | none           | data packaged to leave the platform (the public site)     | no   | yes          |
| none   | none           | platform config: `tfstate`                                | n/a  | n/a          |

SSOT test: prefix in {`stg`, `fact`, `dim`}. Everything else is derived and rebuildable by definition, with no doc lookup. `raw` is kept for rebuilds, but it is the landed source, not the agreed truth.

### Rules

1. One convention on every surface. The namespace carries the prefix and the table name does not repeat it (`fact.payment`, full name `pay.fact.payment`). Outside the catalog, where there is no namespace (site Parquet, DuckDB), the name is `<prefix>__<name>` (`mart__fraud_daily`).
2. Closed set. A new prefix joins only with a policy row (retention, writers, readers) that no existing prefix covers. Reuse over invent. `exp` joins because the public site is a real outbound flow.
3. SSOT by placement. Only the owning pipeline's principal can write to `stg`, `fact` and `dim` (Polaris grants), so a hand-made table cannot become SSOT. Promotion means rebuilding it as a dbt model through a PR, never renaming it in place.
4. Every `stg`, `fact` and `dim` table has a dbt model contract, an owner, a description and column descriptions. A CI check fails on any table outside the six namespaces or any SSOT table missing these.
5. Metadata columns on every table: `_logical_date`, `_loaded_at` (UTC), `_source`.

### Date and time

1. A column ending in `_at` is a timestamp in UTC; a column ending in `_date` is a calendar day.
2. `<stem>_tz` holds the zone for `<stem>_at`. An entity's own zone is `tz` on its table.
3. Zones are strings with IANA names (`Asia/Bangkok`), never offsets. Times use native types, never strings or epoch numbers. A source that sends only an offset keeps it as `<stem>_utc_offset_min`.
4. A leading `_` marks platform metadata (`_loaded_at`, `_logical_date`, `_source`).
5. A logical date is a UTC calendar day. A local cut-off, if one is ever needed, takes its zone from config.
6. `_loaded_at` is the one allowed wall clock read: the run's entry point reads it once and passes it in. Determinism tests leave it out.

### Policy per prefix

| Prefix               | Writers (principal)                                          | Readers                                 | Retention and maintenance                                             |
| -------------------- | ------------------------------------------------------------ | --------------------------------------- | --------------------------------------------------------------------- |
| `raw`                | `sa-spark` (ECB), `sa-flink` (CDC)                           | pipelines only                          | rolling window (the state size cap), never rewritten, compaction only |
| `int`                | any pipeline                                                 | pipelines only                          | expires after 7 days; replay window for quarantined rows              |
| `stg`, `fact`, `dim` | owning pipeline: `sa-dbt`; `sa-flink` for `fact.fraud_alert` | analysts, Text-to-SQL, Feast            | kept; snapshot expiry and compaction                                  |
| `mart`               | `sa-dbt`, `sa-feast`, `sa-ml`                                | broad: site build, Text-to-SQL, scoring | rebuilt freely                                                        |
| `log`                | services                                                     | ops                                     | 7 days                                                                |
| `exp`                | site build, only after a PII check                           | Pages deploy                            | latest build only                                                     |

Text-to-SQL uses a read-only principal on `fact`, `dim` and `mart` only: never `raw` or `int`, and PII columns through masked views. That is the access control demo.

### Tables in this domain

| Table                                                                             | Grain or content                                                                 | Written by      |
| --------------------------------------------------------------------------------- | -------------------------------------------------------------------------------- | --------------- |
| `raw.oltp_payments`, `raw.oltp_cards`, `raw.oltp_merchants`, `raw.oltp_customers` | CDC rows as received, with the original payload                                  | Flink (stage 1) |
| `raw.ecb_fx_rates`                                                                | ECB XML as received, parsed where possible                                       | Spark (stage 2) |
| `int.quarantine__ecb_fx_rates`                                                    | rows that fail typing or basic rules, with a reason column                       | Spark           |
| `int.payment_fx_converted`                                                        | dbt intermediate model                                                           | dbt             |
| `int.wap__<namespace>_<table>`                                                    | the day's audit build before publish                                             | dbt             |
| `stg.payment`, `stg.card`, `stg.merchant`, `stg.customer`, `stg.fx_rate`          | one conformed row per entity version, typed and deduped                          | dbt             |
| `dim.card`, `dim.merchant`                                                        | SCD2 (`valid_from`, `valid_to`, `is_current`, surrogate key), from dbt snapshots | dbt             |
| `dim.customer`, `dim.currency`, `dim.date`                                        | type 1 dimensions                                                                | dbt             |
| `fact.payment`                                                                    | one row per payment attempt, keyed to the dimension rows valid at payment time   | dbt             |
| `fact.refund`, `fact.settlement`                                                  | one row per refund, one per settlement                                           | dbt             |
| `fact.fx_rate_daily`                                                              | periodic snapshot: one row per currency per TARGET business day                  | dbt             |
| `fact.fraud_alert`                                                                | one row per alert raised, by Flink rule or model                                 | Flink (stage 1) |
| `mart.fraud_daily`, `mart.merchant_risk`                                          | wide, prejoined tables for the site and Text-to-SQL                              | dbt             |
| `mart.card_features`                                                              | streaming and batch card features (Feast offline source)                         | Flink, dbt      |

- SCD2 in use: the scenario calendar re-categorises a merchant (new risk category). Fraud by merchant category then reports each payment under the category valid at payment time, not today's. The scenario has a test.
- Buckets, one per prefix (local buckets cost nothing, and each is a unit of policy): `bkt-<env>-pay-raw-<suffix>`, `-int-`, `-stg-`, `-fact-`, `-dim-`, `-mart-`, plus `-mart-ml-` for model files and drift reports, `-log-airflow-`, `-exp-site-`, and `bkt-<env>-pay-tfstate-<suffix>`. Each namespace's location is its prefix's bucket.
- dbt: `models/stg/`, `models/int/`, `models/dim/`, `models/fact/`, `models/mart/`, with a `generate_schema_name` override so the folder is the namespace, unchanged in every environment.

## Data quality

Built in P3. One tool per layer.

| Layer                                              | Tool                                                  | Catches                                 |
| -------------------------------------------------- | ----------------------------------------------------- | --------------------------------------- |
| Producer and consumer boundary (Kafka topics, CDC) | datacontract-cli (Open Data Contract Standard)        | schema and meaning broken at the source |
| `raw` tables (Spark output)                        | Great Expectations (GX Core)                          | bad raw data; gates write-audit-publish |
| `stg`, `fact`, `dim` (SSOT)                        | dbt tests, dbt unit tests, model contracts (required) | broken transform logic                  |
| `mart`                                             | dbt tests                                             | broken derived tables                   |
| Over time                                          | OpenMetadata profiler and test suites                 | freshness, volume, anomaly trends       |
| ML features                                        | Evidently                                             | feature and prediction drift            |

Write-audit-publish, so a failure leaves prod at yesterday and the site shows the day as quarantined:

- `raw`: Spark writes the new logical date to an Iceberg branch, GX runs on the branch, and only a pass fast-forwards it into `main`. A failed branch is kept for inspection.
- `stg`, `dim`, `fact`, `mart`: dbt builds the day into `int.wap__*` audit tables, dbt tests run there, and only a pass publishes into the target namespace. Trino's support for writing to Iceberg branches is doubtful, so dbt does not rely on it.

The site has a data quality page with each day's results by layer.

## Dead-letter queues

Built in P2. Record-level failures go to a dead letter: not silently dropped, and not failing the whole run.

| Where                 | Bad record                          | Goes to                                                                                    |
| --------------------- | ----------------------------------- | ------------------------------------------------------------------------------------------ |
| Java market connector | malformed exchange message          | `pay.market.trades.v1.dlq` topic                                                           |
| Java DataStream job   | undeserializable or invalid event   | DLQ topic through a side output                                                            |
| Flink SQL rules       | rows failing validation             | DLQ sink table through a validation view (not `ignore-parse-errors`, which drops silently) |
| Spark `raw` ingest    | rows failing parsing or basic rules | `int.quarantine__<table>` Iceberg table with a reason column (7-day replay window)         |

- Kafka Connect's DLQ settings apply to sink connectors only, and Debezium is a source connector. A breaking change at the source makes the registry reject the schema and the Debezium task fail. Detection is connector status monitoring plus the contract check, not a DLQ.
- Replay: `bake dlq replay <topic>` reprocesses dead letters after a fix.
- DLQ size and oldest-message age go to Grafana and the site; scenario tests assert the expected DLQ counts.

## AI layer

Built in P4, except the Steering files, which exist (P0 PR 01).

- Repo: Steering files (`AGENTS.md` and what it points to) from bakefile's Factory.
- Text-to-SQL eval: golden questions against Trino and the semantic layer.
    - Ollama with a small cached model on every CI run, after heavy services stop.
    - Claude baseline on manual dispatch, key in the `p-approval` GitHub Environment behind approval.
    - Eval with and without OpenMetadata context (descriptions, glossary, PII tags; PII columns never shown to the model).
    - Scores published on the site.
- MCP: a Python MCP server over metrics, lineage and freshness, plus OpenMetadata's built-in MCP server.
- ML: Flyte runs the fraud model (trained on Feast point-in-time features, scored against the simulator's labels), LanceDB embeddings, Evidently drift, and the Text-to-SQL evals. Whether Flyte stays is still open ([ADR 0002](../adr/0002-airflow-for-platform-flyte-for-ml.md)).
- Real-time scoring: the Go service calls a Python scoring service at payment time, which reads online features from Redis. The site shows scoring latency. Cut line if P4 runs long: offline only.
- The site compares Flink rules and the ML model against true fraud labels.

## bake

The root bakebook and `bakelib_next/` exist (P0 PR 01), and so do the root commands `up`, `down` and `console` (P0 PR 03), `e2e` and `publish-site` (P0 PR 16), and `handoff save` and `handoff load` (P0 PR 10); every other root command is planned, built in the PR named beside it.

- Root bakebook: `ZervFlowFactory`, `PythonSpace`, `MetaBakebook`, `PreCommitSpace`, `LocalMarkdownTrackerFactory`, `SecurityGitHubActionsSpace`, and `GlossaryLayoutFactory` from `bakelib_next`. They write the Steering files, the tracker layout and the managed `ci.yml`, `cd.yml`, `lint.yml`, `test.yml`, `semantic-pull-request.yml` and `security.yml`. `bake lint` also checks every relative link and anchor between the Markdown files, offline.
- Each leaf folder of the tree is a SubBakebook with its own environment, listed in the root bakebook's `sub_bakebooks`. Leaves are linted and tested through `bake foreach lint` and `bake foreach test`, locally and in CI (`.github/workflows/foreach-lint.yml` and `foreach-test.yml`), so a leaf needs no root command of its own. Before `bake foreach` and before `e2e` calls a leaf, the root bakebook runs `uv sync` in each Python leaf that has no `.venv` yet: without one, `uv python find` walks up to the root's `.venv`, and bake loads the leaf's bakefile there, where the leaf's own package is missing. A leaf that runs jobs but is not core (`producer/1-ingestion/batch-ingest`, `consumer/site`) is listed in `sub_bakebooks` as one of `JOB_LEAVES`, not in `CORE_LEAVES`.
- The site leaf's `lint` (`tsc --noEmit`) and `test` (`node --test`) run in its pinned Node image on a copy of the leaf, installed with `npm ci --ignore-scripts` from the committed `package-lock.json`. Its `test` starts the object store in a Compose project of its own (`dpbox-test-<random>`) through the object store leaf's `up`, runs the tests in a container on the network the leaf's `network` prints, and stops it again with `down --volumes`.
- `up` and `down` start and stop the core only; `up <stage>` (PR 07) adds one stage on top. `up` is a stepped command (one step per core component) that calls each component leaf's own `up`, which writes the leaf's image env file first; `down [--volumes]` stops the whole shared Compose project at once. A leaf's own `down` stops only the services in its own Compose file, without `--remove-orphans`, so other components keep running. Each later core component adds its leaf to `CORE_LEAVES` in the root `bakefile.py`, which gives `up` one more step. `console` prints the URL and login of the object store's web console, from the leaf's own `console`. The object store leaf's `up` also writes a gitignored `.aws/config` with the store's keys and current S3 endpoint, and `mise.toml` points `AWS_CONFIG_FILE` and `AWS_SHARED_CREDENTIALS_FILE` at it, so `aws` inside the repo reaches the local store. Then it creates the platform's missing buckets for `ENV` (see "Platform config"). The leaf's `network` prints, as JSON, the Docker network the store runs on and its S3 endpoint on that network, for a leaf that runs containers beside the store; the root reads the same two values from the `object_store` package.
- The root, the site leaf and the object store leaf each pick their per-environment values from `ENV` through Env Bakebooks (see "Environments and CI"); a leaf that does not read `ENV` (the batch ingestion leaf) has none.
- `e2e [STAGE] --logical-date YYYY-MM-DD` runs one logical date through the stages (see "Running end to end").
- `handoff save --to DIR` and `handoff load --from DIR` carry the core's volumes between stage jobs (see "Handoff between stages").
- `publish-site --site DIR` publishes a built site to `ENV`'s `site_folder` of `origin`'s `gh-pages` branch with `bakelib_next.pages` (see "Environments and CI"); `p`'s folder is the root.
- Planned root commands: `state` (PR 11), `check-archived-repos` (PR 12), `measure` (PR 14), `fixtures` (P1), `dlq` (P2).
- `bakelib_next/`: code meant to port to bakefile's `bakelib`, under five rules:
    1. Generic only: nothing project-specific hard-coded (no `pay`, env codes or repo names); everything comes in as parameters.
    2. Imports only `bake`, `bakelib` and its own dependencies, never this repo's code. This is a convention that review keeps; no lint check enforces it.
    3. Its own tests, inside the folder, so they move with it.
    4. Its own Python project, linked by a path source like any other leaf (see "Layout") and imported as `bakelib_next`, so porting is moving the folder and changing the dependency.
    5. A stable module moves to bakefile as its own PR; after the release, it is deleted here and the bakefile pin bumped.
- Pinned to bakefile 0.0.105 or later, the first release with every class above.
- Plain commands in the bakebooks first. A Compose, JVM (Gradle) or Terraform Space goes to the bakefile backlog only after the same pattern has repeated here, so this project does not turn into a second one.

## Running end to end

The staged run starts in P0 with two stub stages: stage 2 (PRs 07 and 08) and stage 5 (PR 09). Stage 0 arrives in P1, stage 1 in P2, stage 3 in P3 and stage 4 in P4.

The whole platform at once needs about 25 to 30 GB of memory, which fits neither a GitHub runner (16 GB) nor a default Docker Desktop VM. So the only run mode is staged, locally and in CI alike ([ADR 0004](../adr/0004-staged-runs-with-independent-deterministic-stages.md)).

A stage is a group of services that must run at the same time because they talk to each other. It does one step of the logical date, writes its outputs to shared storage, and stops. Each stage is one Compose profile, one entry in `bake e2e`'s stage list and one CI job.

A stage is named `<number>-<short name>` (`2-batch`) everywhere: Compose profile, CI job and command argument, with no bare alias. Stages have no folders (see "Layout").

`bake e2e [STAGE] --logical-date YYYY-MM-DD` is built in P0 PR 16; its stage list holds `2-batch` and `5-site` so far:

- Without `STAGE` it runs every stage in number order; with one it runs that stage alone. An unknown stage fails with the list of stage names, and a missing `--logical-date` fails: no run falls back to today.
- Its entry point reads the wall clock once, as UTC, for `_loaded_at`, and passes it into each job with the logical date. No job reads the clock.
- It runs `bake up` only when the core's object store is not running, and `bake down` (never `--volumes`) afterwards only if it ran `bake up`, also when a stage fails. It never deletes data, so a second logical date builds on the first.
- It builds the bucket names from the platform config and reads the store's S3 endpoint, and hands both to each job, with the store's keys through `AWS_CONFIG_FILE`; jobs build no names.
- `2-batch` runs the batch ingestion leaf's `write-hello`: one Parquet row (`greeting`, `_logical_date`, `_loaded_at`, `_source`) at `hello/_logical_date=YYYY-MM-DD/part-0.parquet` in `bkt-<env>-pay-raw-<suffix>`, over S3 only. If that day's path already holds an object it writes nothing, so a rerun keeps the original `_loaded_at`; a missing bucket fails the run. PR 07 replaces the writer with Spark.
- `5-site` runs the site leaf's `export`, then its `build`, each in the site leaf's pinned Node image (`consumer/site/images.yaml`, named through `IMAGE_REGISTRY`) on the core's Compose network. The root passes the site leaf that network and the store's endpoint on it (`http://store:9000`), both from the object store leaf. `export` reads every `hello/*/*.parquet` object in the `raw` bucket with DuckDB's Node package (`@duckdb/node-api`) and writes them, ordered by `_logical_date`, to `exp__hello.parquet` in `bkt-<env>-pay-exp-site-<suffix>`, replacing the last export. `build` runs `astro build --base <base>`: the page reads the export with DuckDB at build time and shows the row count and the last logical date, in elements with the test ids `row-count` and `last-logical-date`. The base is the repo's Pages prefix plus `ENV`'s `site_folder`: `/e2e-data-platform-in-a-box/d/`, `/e2e-data-platform-in-a-box/n/`, or `/e2e-data-platform-in-a-box/` for `p`. The prefix is one value, `site_base_prefix` in the root `bakefile.py`, which the root passes to the site leaf as `SITE_BASE_PREFIX`; a custom domain later sets it to `/`. Locally the page builds under the same base, so the e2e test checks the links Pages serves. The root has `build` write the site to the gitignored `consumer/site/build/<compose project>/` (`built_site_dir` in the root `bakefile.py`), so two worktrees never overwrite each other's. PRs 08 and 09 read the export from Trino and add DuckDB-WASM and Plot to the page.

A run ends at the built page; `bake e2e` publishes nothing. A deploy runs each stage as its own CI job and publishes the last stage's page through `bake publish-site` (see "Environments and CI").

Each stage's own services (from PR 07) start, work and stop in turn inside the run.

| Stage                       | Runs                                                                                                                            | Reads                                                       | Writes                                                                          |
| --------------------------- | ------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------- | ------------------------------------------------------------------------------- |
| 0. env data (`n`, `d` only) | read-only copy of `p`'s store and Postgres, replicator or masker                                                                | `p`'s latest snapshot                                       | OLTP history, `raw.*`, the day's OLTP writes to replay in stage 1               |
| 1. streaming                | Postgres, Go service plus simulator, Kafka, Debezium, schema registry, Flink, Java market connector, Redis plus scoring service | yesterday's state and model; in `n` and `d`, stage 0's copy | `raw.oltp_*`, `fact.fraud_alert`, `mart.card_features`, DLQs, streaming metrics |
| 2. batch                    | Spark, Trino, dbt                                                                                                               | `raw`, ECB rates                                            | `stg`, `dim`, `fact`, `mart`, quarantine tables, write-audit-publish results    |
| 3. catalog                  | OpenMetadata, OpenSearch                                                                                                        | tables, dbt artifacts, lineage events                       | catalog snapshot, profiler and quality results                                  |
| 4. AI                       | model training, Feast, Ollama                                                                                                   | `fact`, `dim`, `mart`, catalog snapshot                     | new model, drift report, Text-to-SQL scores                                     |
| 5. observability and site   | Prometheus, Grafana, Astro site build                                                                                           | everything above                                            | dashboards, built site                                                          |

- Core services run under every stage: the object store, Polaris and its Postgres, Airflow (from P1). Airflow orchestrates the work inside a stage; `bake` sequences the stages. P0 has no Airflow: `bake` runs the stub jobs directly.
- Memory target: each stage peaks at 8 GB or less (Spark in local mode, one Flink JobManager and TaskManager, single-node Trino, Airflow `LocalExecutor`, capped heaps). A stage over the target splits. `bake measure <stage>` (PR 14) enforces it: it brings up the stage's Compose profile with its real images, idle and then under a smoke workload, writes one JSON file per stage (peak memory per container, total peak, image disk, duration) and a job summary table, and fails when the total peak is over 8 GB. P0 measures only the stages it runs (batch and site); each later phase measures its own stage when it builds it, with its own images.
- Streaming runs as a bounded job: Flink processes the day's CDC and stops with `--drain` to a savepoint, so Iceberg commits stay exactly-once. Event-to-alert latency is real and measured, but streaming does not run beside batch.
- Real-time scoring in stage 1 uses the model trained in stage 4 the day before, as in production.
- Day 1 has no model: stage 1 raises alerts with the Flink rules only until stage 4 has trained the first model, and the site marks those days as rules only.
- Stage 0 runs only in `n` and `d`. In `p`, stage 1 creates the day's data itself: the simulator writes the OLTP, and Debezium and Flink land it in `raw`. ECB rates are pulled in stage 2.
- Order inside a stage: Compose up, `terraform apply` for `core` then the stage's own project (if any), pipelines, Compose stop.
- `bake up <stage>` (PR 07) starts the core plus one stage from the last state, for working on one part without the rest.

### Handoff between stages

Built in P0 PR 10 (every volume of the core's Compose project); Polaris's Postgres joins with PR 05 and the OLTP dump in P1.

Everything a stage writes ends up as files in a few Docker volumes:

- The object store's volume: Iceberg data and metadata files, site exports, reports, models, Terraform state.
- Polaris's Postgres volume: the catalog (which tables exist, their current snapshot).
- A `pg_dump` of the OLTP Postgres and the simulator's position (seed, calendar date).

Locally `bake e2e` without a stage moves nothing: the volumes stay on disk between stages. To carry them to another job or machine, two root commands work the same locally and in CI, with `bakelib_next.handoff`:

- `bake handoff save --to DIR` runs `bake down` (no `--volumes`), then writes one `<volume>.tar` per Docker volume labelled with the core's Compose project, and a `volumes.json` with each volume's name, into `DIR`, which must be absent or empty. The handoff stops or dumps every service before it copies the service's files, so the copy is consistent.
- `bake handoff load --from DIR` refuses while the project has any container, running or stopped, then replaces the project's volumes with the archives in `DIR`. The next `bake e2e <stage>` starts the core on top of them.
- The archive is named by the Compose volume key, not the project, so save and load may run under different project names. `load` restores each volume under the name Compose gives it: the saved name when the Compose file sets `name:`, else `<project>_<volume>` for the loading project. A new volume in the core joins the handoff with no change to it. The tar runs in the BusyBox image pinned in the root `images.yaml`.

In CI each stage job of a deploy loads the previous stage's artifact, runs its stage, saves and uploads its own (see "Environments and CI"). Kafka, Flink checkpoints and OpenSearch are not carried: each finishes inside its own stage.

### Stages run on their own

Built in P1 (fixtures).

A stage needs only its inputs, not the stage before it. Input comes from one of three places:

| Source     | What                                                                                             | Used by                                                  |
| ---------- | ------------------------------------------------------------------------------------------------ | -------------------------------------------------------- |
| Chain      | the previous stage just ran                                                                      | `bake e2e`, deploys, the daily run                       |
| Last state | `p`'s release asset or local `./.state/`                                                         | `bake up <stage> --from p`, local work on realistic data |
| Fixture    | a small boundary snapshot per stage, generated from the seed (a few logical dates, small volume) | PR checks, fast stage tests                              |

- Each stage boundary is a contract: a defined set of Iceberg tables and schemas, the same ones the data contracts describe.
- `bake fixtures refresh` reruns the chain on the seed and saves fresh boundary snapshots. Full e2e always runs the real chain, so a stale fixture cannot hide a break for long.
- Fixtures are assets of a `fixtures` release, listed in a committed manifest (name, sha256) and cached in a gitignored folder. No data file goes into git.
- Fixtures prove the logic; volume-dependent results (performance, drift, model quality) come from the chain on real state.

### Determinism

Built in P3 (the determinism test); the rules hold from the first stage in P0 PR 07.

A stage's output depends only on its input snapshot, the logical date and its config. Running it in the chain or alone on the same input gives the same table contents (not identical files).

| Source of difference                        | Rule                                               |
| ------------------------------------------- | -------------------------------------------------- |
| Wall-clock time                             | the logical date is passed in; no `now()` in logic |
| Randomness (simulator, training, sampling)  | fixed seeds                                        |
| Kafka arrival order, Flink processing time  | event time and watermarks only; dedup keys         |
| Live market feed                            | external, excluded from comparisons                |
| LLM answers                                 | temperature 0; scores compared within a tolerance  |
| Iceberg snapshot IDs, file names and layout | compare table contents, not files                  |

A determinism test runs the chain, saves each boundary, reruns each stage alone on its saved input and asserts the outputs match.

### Logical date

Built in P0 PR 16 (the input) and PR 11 (catching up); the Airflow mapping in P1.

- Each run processes one logical date, loaded incrementally and idempotently: a rerun of the same logical date leaves the same rows.
- The logical date is an input to the run, never read from the wall clock. The simulated date is the real date, because the ECB publishes only on real TARGET business days.
- A missed logical date is caught up on the next run, one day at a time.
- Airflow mapping (P1): the DAG uses a daily-interval timetable (`CronDataIntervalTimetable`, or `CronTriggerTimetable(..., interval=timedelta(days=1))`) and passes the date of its `data_interval_start` as the logical date. In Airflow 3, `logical_date` always equals `data_interval_start`, and a bare `@daily` or cron string resolves to `CronTriggerTimetable` with a zero-width interval: the run at 00:00 on 14 December then has both set to 14 December, the run day, not the day of data. With a daily interval, that run's `data_interval_start` is 13 December. A check at the start of P1 (a run triggered at 00:00 on 14 December processes logical date 13 December) proves it.

### State between runs

Built in P0 PR 11.

- The state is the same set of volumes as the stage handoff: the object store, Polaris's Postgres, the OLTP `pg_dump` and the simulator's position. The next run restores the dump and Debezium streams only new changes (snapshot mode `no_data`), so old rows are not re-emitted.
- State store with two backends: `local` (`./.state/`, default) and `github-release` (CI, chosen by an env var). Commands `bake state pull`, `push`, `reset` and `rollback`. With no state, the run rebuilds from the seed.
- A `p` run pulls its state, runs the logical date (catching up any missed ones first) and pushes the state back.
- Only `p` keeps state as a release asset, in one `state` release ([ADR 0003](../adr/0003-ephemeral-ci-platform-with-p-only-state.md)). `p` is always protected: the last 3 assets are kept, and `bake state rollback` restores an older one, so a bad run (from `main` or a `deploy-p` PR) never forces a rebuild from the seed.
- Size cap: rolling window of detailed data (for example 90 logical dates, set from P1's measurement), `fact` and `dim` aggregates kept, Iceberg snapshot expiry and compaction before saving.

## Images

Built in P0 PR 03 (the object store's pin file, its env file and the Renovate config) and PR 12 (the mirror and the dependency checks).

- Each component leaf pins its own images as `name:tag@digest` in its own pin file (the object store's is `undercurrents/platform/object-store/src/object_store/images.yaml`, the site's `consumer/site/images.yaml`, and the root's `images.yaml` holds the BusyBox image of `bake handoff`); the Iceberg jar versions go in the pin file of the leaf that uses them. Each PR adds only the images its own components start. The leaf's `up` writes a gitignored env file from its pin file before it starts Compose, so local runs and CI pull the same digests. The site leaf starts no Compose service: it names its Node image with `docker run`, from its pin file and `IMAGE_REGISTRY`. Each image is named `<IMAGE_REGISTRY>/<repository>:<tag>@<digest>`; an empty `IMAGE_REGISTRY` names the pinned upstream refs, for use before the mirror exists.
- Each leaf's tests run a guard over the leaf's own folder: it fails on a Compose service with a hard-coded image or an `IMAGE_*` variable the leaf's pin file does not define. The pin code lives inline in the object store leaf until a second component needs it (PR 05), when it moves to shared code; until then no guard covers a Compose file outside a leaf that has the code.
- A mirror job copies each image, all architectures, to public GHCR with `crane copy`, keeping the upstream path and digest. It pulls from Docker Hub anonymously and only for digests not yet on GHCR, so a Renovate bump is a handful of pulls, well under the 100 per 6 hours. It collects the pins from every leaf's pin file, and runs when a pin file changes and weekly. Every other job pulls from GHCR with `GITHUB_TOKEN`; a pulled upstream tag or a Docker Hub limit cannot break the daily run.
- The images total more than the 10 GB Actions cache, so each job pulls only its own stage's images, after a step that deletes the runner's preinstalled toolchains.
- Image-heavy jobs run on `ubuntu-24.04-arm`, pinned (same architecture as the Mac, 46 GB free before cleanup). `ubuntu-latest` is 26.04 with Docker 29, whose containerd image store roughly doubles image disk; moving to 26.04 needs the storage driver set. Light jobs stay on x86: lint is pinned to `ubuntu-26.04`, and `test.yml`'s Linux leg uses `ubuntu-latest`.
- Renovate bumps digests and patch tags in one batched weekly PR against `develop` (a custom regex manager over every leaf's pin file, in the bake-managed `.github/renovate.json5`) and the runner label (its `github-runners` datasource). A minor or major tag waits for a tick on the Dependency Dashboard, since it can break the proven version matrix. `bake update` owns every other version, so Renovate's other managers are off.
- Dead dependencies: Renovate's `abandonments:recommended` preset lists packages with no release for a year, and a weekly `bake check-archived-repos` looks up the GitHub repo behind each upstream image and opens a `.tracker/` issue for each archived one. Renovate alone misses images outside Docker Hub, and a repo archived soon after its last release.

## Swappable components

Built in P0 PR 03 (the object store seam and its contract tests) and PR 13 (the SeaweedFS backup and the compat job); each other component's seam arrives with the component.

Any component can die (MinIO's community edition did), so each is swappable from day one ([ADR 0007](../adr/0007-swappable-components-behind-protocol-seams.md)).

- Components meet through standard protocols, never product-specific features: S3, Iceberg REST, the Kafka protocol, JDBC, OTLP. A product-specific feature is allowed only behind that component's adapter, and the README lists it as migration debt.
- One setting picks the option, for example `OBJECT_STORE=rustfs|seaweedfs`: its Compose service, config fragment and adapter steps.
- One conformance test per protocol runs against every option. For S3: buckets, conditional writes (Terraform locking), STS, a Polaris write and read. It runs as the component leaf's tests, through `bake foreach test`.
- One primary option runs the daily chain and is the only one that produces fixtures. Backups run in a compat job weekly and on PRs that touch the platform.
- Backups: the object store in P0 (SeaweedFS; if its STS fails conformance, it stays on static keys and the README says so). Each other component's backup is decided at its phase start: catalog in P1 (Lakekeeper a likely candidate), schema registry in P2. The rest keep the protocol seam with no second option until there is a reason.

## Environments and CI

The CI pattern and its `lint` and `test` jobs exist (P0 PR 01). From P0 PR 16, `ci.yml` also calls `e2e.yml` on every PR: one job on `ubuntu-24.04-arm`, with no secrets, runs the root e2e test (`tests/e2e/`: `bake e2e` for 2026-01-01 and 2026-01-02, then a rerun of 2026-01-02, checking the page's row count, last logical date and that every absolute link starts with `d`'s base; then `2-batch`, `bake handoff save`, `bake down --volumes`, `bake handoff load` and `5-site`, the handoff a deploy performs, run in one job). It gates every PR deploy and uploads nothing. The root `bake test` skips `tests/e2e/`, which needs Docker. Deploys are built in P0 PR 10, `p`'s state in PR 11 and the daily schedule in PR 15.

Every deploy is a staged run of one logical date into one environment, ending in that environment's site on Pages. `deploy-env.yml` (`workflow_call` only) deploys one environment, with inputs `env`, `logical_date`, `lock_owner`, `release_lock` and `require_approval`. Its jobs, in order:

1. `lock` takes the environment lock through zerv's `shared-lock.yml`, keyed by the env, with the wait timeout 0: when another owner holds it, the deploy fails at once and names the holder.
2. One job per stage, `stage-2-batch` then `stage-5-site`, on `ubuntu-24.04-arm`: `bake handoff load` from the previous stage's artifact (none for the first stage), `bake e2e <stage> --logical-date D`, `bake handoff save`, upload. Each stage but the last uploads `state-<env>-<stage>` with 1-day retention. The last uploads `state-<env>-final` with 7-day retention instead, plus the built site as `site-<env>` with 1-day retention. A new stage needs a new job.
3. `approve` waits for a reviewer of the `<env>-approval` GitHub Environment when the caller sets `require_approval`, and is skipped otherwise.
4. `publish` downloads `site-<env>` and runs `bake publish-site`, after `approve` succeeds or is skipped, never after a failed stage.
5. `release-lock` releases the lock through zerv's `shared-unlock.yml` when the caller sets `release_lock`, whatever happened before it, and leaves alone a lock another owner holds.

- The stage jobs and `publish` run in the GitHub Environment named after the env, which has no reviewer. Only a PR's `deploy-p` sets `require_approval`, so it waits once, after the last stage and before the public site changes; a `main` deploy of `p` waits for nobody. Each sets `COMPOSE_PROJECT_NAME=dpbox-<env>`, and every artifact name carries the env, so deploys of different envs in one run never collide.
- A PR deploys through `ci.yml`: one job per label, `deploy-d`, `deploy-n` and `deploy-p` (a job-level `if` cannot read a matrix), each after `e2e`, `check-deploy-env-labels` and `logical-date`, with no status function in its condition, so a failed or skipped `e2e` skips the deploy. The PR owns the lock as `refs/pull/<number>/merge` and keeps it across pushes; `pr-unlock.yml` releases it when the PR closes or loses the label.
- A push to `main` deploys through `cd.yml`'s `deploy`, which runs only on `refs/heads/main` (`workflow_dispatch` can name any branch): one matrix over `d`, `n` and `p` with `fail-fast: false`, owning the lock as the commit SHA and releasing it at the end. It runs beside `cd.yml`'s other jobs without waiting for them. When a PR holds an env's lock, that env fails at once and the others go on; to recover, remove the PR's label, which releases its lock, and rerun the failed job.
- The logical date is computed once per caller, as yesterday in UTC, by `logical-date.yml`, which `ci.yml` and `cd.yml` both call, and reaches every stage as input. It is the deploy's one wall-clock read.
- `ci.yml` does not run on label events. Its `check-deploy-env-labels` job reads the PR's `deploy-` labels when it runs, through zerv's `shared-check-pr-labels-with-prefix.yml`, so a new label takes effect on the next push or a rerun of the PR's CI. Every push to a labelled PR redeploys.
- Every deploy step is safe to interrupt and to repeat: the lock is owned by the PR or the commit, publishing is one leased push, and artifacts are written whole.
- Jobs with `contents: write`: `lock`, `publish` and `release-lock` in `deploy-env.yml`, their callers in `ci.yml` and `cd.yml`, and `pr-unlock.yml`'s `unlock`; bake's managed `tag-pre-release` (in `ci.yml`), `semantic-release` and `create-version-prefix-tags` (in `cd.yml`) keep theirs.
- Until PR 18, the `deploy-` labels, the `d`, `n` and `p` GitHub Environments, the `p-approval` Environment with its required reviewer, and Pages serving from the `gh-pages` branch are set up by hand.

Conventions from bakefile and gcp-landing-zone (zerv shared workflows). The environment codes are `d`, `n` and `p`, not dev, staging and prod: `d` runs PR code, `n` the milestone candidate, and `p` is production, the public site.

| Env | Data                                                                                     | Runs                                                                                                 | Site                             |
| --- | ---------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- | -------------------------------- |
| `d` | masked from `p` on every deploy (`--scale 0.1`), final state as a 7-day Actions artifact | PR code, small volume, no AI stage                                                                   | `/e2e-data-platform-in-a-box/d/` |
| `n` | replicated from `p` on every deploy (`--scale 1`), 7-day Actions artifact                | milestone candidate, all stages, write-audit-publish; `stg`, `dim`, `fact` compared with `p`'s       | `/e2e-data-platform-in-a-box/n/` |
| `p` | persistent release-asset snapshot, always protected; the simulator writes here           | milestone code on `main`; a PR deploy waits for approval in `p-approval`, which holds the Claude key | `/e2e-data-platform-in-a-box/`   |

- `p` and `n` sit inside the sensitive data boundary; `d` sits outside it.
- In P0 every deploy starts from the seed: `d` and `n` until stage 0 exists, `p` until its state arrives in PR 11.
- The site's path is the repo's Pages prefix, `/e2e-data-platform-in-a-box/` (`site_base_prefix` in the root `bakefile.py`), plus the env's `site_folder`. Pages allows one custom domain per repo, so a custom domain later keeps a folder per env and sets the prefix to `/`.
- The env set is bakelib's `GcpLandingZoneEnv` preset, used as is. It ranks `d` lowest, so an unset `ENV` runs as `d`, locally with the local backend.
- The root, the site leaf and the object store leaf take the shape of run-abc's service leaves: a `Base…` bakebook with everything shared, `…D`, `…N` and `…P` subclasses that differ only in `env` and their per-environment fields, grouped in an `EnvBakebooks[Base…]` with attributes `d`, `n` and `p`, and the module's `bakebook` chosen by the group's `get()`. A group of only `d`, `n` and `p` refuses any other `ENV` at load, the preset's other codes included, naming the three. Each leaf keeps its own group, so it still moves to its own repo unchanged.
- A per-environment value is a field, not a branch on the env: `site_folder` (`d`, `n`, or empty for `p`) on the root and the site leaf so far, and P1's scale and refresh kind next. `GcpLandingZoneEnv("d") == "d"` is false, so code that needs the plain code uses `str(env)`, as `object_store.env_code` does for the naming functions.
- Pages uses the `gh-pages` branch deploy mode so `d/` and `n/` can live beside the root.
- `gh-pages` is one orphan commit. Each deploy replaces only its env's folder (the root for `p`, keeping `d/` and `n/`), writes `.nojekyll` (Jekyll would drop Astro's `_astro/`), and force-pushes that branch alone with a lease on the commit it read. When the push fails and the branch has moved, another deploy got in between, so it reads the branch again and retries, up to 3 attempts. The publisher is `bakelib_next/src/bakelib_next/pages.py` (P0 PR 16; the root for `p` from PR 10), called by the root `bake publish-site`.
- PR 18 moves bakefile to 0.0.132 or later and lists its `ZervFlowGitHubSettingsSpace`, which writes a settings file. The GitHub Settings app applies that file from `main`.
    - bakefile fills in the merge settings and the labels its workflow jobs use. The `deploy-` labels are hand-written in the file's `labels` block.
    - The `main` and `develop` rulesets with required checks are hand-written in its `rulesets` block. The Space's own rulesets apply only with deploy events, cover only the default branch and release tags, and cannot require checks.
    - The `d`, `n`, `p` and `p-approval` environments and the reviewer on `p-approval` are hand-written in its `repo` block. The app deletes every environment the file leaves out, so the block also lists `github-pages`.
    - PR 18 builds only Pages mode, which the app does not cover.

### Branches and deploys

The branch model is in use from P0 PR 01; deploys from P0 PR 10.

- `main` holds only milestones. `develop` branches from `main`, features branch from `develop` and squash-merge into it. At a milestone, `develop` squash-merges into `main`, is deleted, and is recreated from `main`, so the two never need syncing.
- A milestone is a phase cut line (P0 to P4), one squash commit and one release on `main`. A phase split into two specs may add a sub-milestone.
- Every branch opens a PR at once, so CI runs on it. A `deploy-d`, `deploy-n` or `deploy-p` label deploys that PR's code to the environment and holds its environment lock until the PR closes or loses the label. A push to `main` deploys `d`, `n` and `p` (see "Environments and CI").
- `deploy-p` speeds up the early work and is removed once things settle; `deploy-d` and `deploy-n` stay.

### Secrets

Built in P0 PR 10 (the secrets list); the first job that reads a secret wires it up.

- P0 needs no secrets: the mirror pulls anonymously and every other job uses `GITHUB_TOKEN`. A person who clones the repo runs `bake up`, `bake e2e` and the tests with no secret and no Bitwarden setup.
- The committed root `fnox.toml` names every secret the repo will need, each with a `description` and `if_missing = "ignore"`, so a missing value never fails a run: `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` (a Docker Hub login for the image mirror, only if anonymous pulls are ever rate-limited) and `ANTHROPIC_API_KEY` (P4's Claude baseline, by manual dispatch in the `p` Environment).
- Its two providers point at the owner's Bitwarden Secrets Manager: `bw-ci` (project `ci`) and `bw-p` (the `p` Environment's own project). Bitwarden stays the one place the owner's values live; GitHub will only ever hold the seed secret `FNOX_BWS_ACCESS_TOKEN`, as a repo secret for `ci` and a `p` Environment secret for `p`'s project.
- A cloner supplies a value by exporting its env var, or by pointing the same name at their own vault in `fnox.local.toml`, which the managed `.gitignore`'s `*.local.toml` already ignores.
- Code reads secrets only as plain env vars; nothing outside `fnox.toml` knows about fnox or Bitwarden. bakefile already ships the Bitwarden support (`FnoxSpace` in bakelib), which the root bakebook takes on when a job first reads a secret, together with the seed secret in GitHub.

### Environment data

Built in P1 (stage 0 and the replicator) and P3 (the masker). Until then `d` and `n` start from the seed.

`p`'s data is treated as real (card numbers, names, emails in the OLTP), as in a real business. `n` sits inside the sensitive data boundary with real data; `d` sits outside it with masked data ([ADR 0005](../adr/0005-n-replicated-d-masked-from-p.md)). Both get their data by environment refresh.

- Only sources are copied: the OLTP history and the `raw` tables. Everything downstream (`stg`, `dim`, `fact`, `mart`, model) is rebuilt by the environment's own pipelines, which also tests them. No file-level copy, so Iceberg paths never point across environments.
- Stage 0 (env data): the `n` or `d` job restores `p`'s snapshot into a second, read-only object store and Postgres (the "production account"), runs the replicator or masker into its own empty stores, stops the read-only copy, then runs the normal stages. The `d` and `n` jobs run in parallel: both read `p`, neither waits on the other.
- In `n` and `d`, stage 1 has no simulator: the latest logical date's OLTP writes from `p` are replayed into the environment's Postgres, so Debezium and Flink see real traffic.
- The first `n` and `d` runs rebuild everything from the copied `raw` with a full refresh; P1 measures that time.

Replicator (`p` to `n`): a faithful copy, unmasked.

Masker (`p` to `d`):

- Driven by the data contracts: the fields marked PII decide the method per column, so masking follows the governance metadata instead of a separate list.
- Same schema, joins intact: card numbers get deterministic tokenization (same card, same token, so joins and fraud features still work); names and emails get seeded Faker values; amounts and timestamps stay real so fraud patterns survive.
- Sampling keeps whole customers with all their cards and transactions (referential integrity).
- Boundary test: after masking, scan `d` for any of `p`'s raw card numbers or emails; a hit fails the run.

### Scale and stress runs

Built in P1 (`--scale`) and P2 (`--rate`, the stress run and the scale page).

The replicator and masker take two knobs, kept at demo scale:

| Knob      | Does                                                                                 | Exercises                                  |
| --------- | ------------------------------------------------------------------------------------ | ------------------------------------------ |
| `--scale` | `0.1` samples, `1` copies, `5` amplifies                                             | batch: Spark, dbt, Trino, compaction       |
| `--rate`  | replays the day's OLTP writes at N events per second instead of loading them at once | streaming: Debezium, Kafka, Flink, scoring |

- Amplifying clones each customer N times with IDs derived from the original ID and the clone number, and seeded time jitter within the same day. Cards, merchants and fraud labels come along, so fraud patterns stay realistic. In `d` it runs after masking. Seeded, so a scaled run stays deterministic.
- Stress run: manual dispatch into `n` with for example `--scale 5 --rate 2000`, comparison with `p` turned off. Not on the daily schedule.
- Measured: stage time and peak memory against the 8 GB target, Kafka consumer lag, Flink backpressure, event-to-alert latency, Iceberg commit time and small-file count before and after compaction.
- A scale page on the site plots scale against time and latency. Caps keep a run within one standard runner's memory and disk; hitting a cap is a result too, showing where single-node stops.

### Triggers

The pattern exists (P0 PR 01), and the deploy rows and `pr-unlock.yml` from P0 PR 10. The other rows below arrive with the PRs that build them.

Only `ci.yml` (PR opened, pushed or reopened, manual dispatch) and `cd.yml` (push to `main`, manual dispatch, schedules) start work; every other workflow is `workflow_call` only and runs as one of their jobs. The exceptions keep their own trigger: `semantic-pull-request.yml` (the PR title), `security.yml` (managed by bakefile) and `pr-unlock.yml`, which releases a PR's environment locks through zerv's `shared-pr-unlock.yml` when the PR closes or loses a `deploy-` label. CI cancels a superseded run, at any point of its deploy; CD never cancels. `ci.yml` has no `labeled` trigger, so adding a label never restarts CI: a label takes effect on the next push or a rerun of the PR's CI. A manual run of `ci.yml` has no PR and so no labels: it runs the checks, and tags and deploys nothing.

| Trigger                                    | Runs                                                                                                                                                                                    |
| ------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| PR, no label                               | `bake foreach lint`, unit tests, dbt on DuckDB, each changed stage alone on its fixture (path filters), the mirror if a pin file changed, the compat run if the PR touches the platform |
| `pre-release` label                        | zerv pre-release version, GHCR images with the pre-release tag                                                                                                                          |
| `deploy-d` / `deploy-n` / `deploy-p` label | staged deploy of the PR's code into that env, holding its environment lock until the PR closes or is unlabelled                                                                         |
| push to `main` (a milestone)               | semantic-release version, GHCR images, deploy `d`, `n`, `p`                                                                                                                             |
| daily schedule                             | `p`'s next logical date on `main`'s code, state snapshot, site                                                                                                                          |
| manual dispatch                            | any of the above, plus the Claude baseline and stress runs (`scale`, `rate` inputs)                                                                                                     |
| weekly schedule                            | compat run of backup options, dead-dependency check, image mirror catch-up                                                                                                              |

GitHub disables scheduled workflows after 60 days without repo activity; accepted, the site shows the last run date.

[adr-0008]: ../adr/0008-astro-duckdb-wasm-observable-plot-site.md
