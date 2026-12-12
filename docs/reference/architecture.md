# Architecture

How the platform is built: each part, its role and the alternatives rejected for it. This is the agreed design. Parts not built yet are marked with the phase that builds them; the [roadmap](roadmap.md) holds the phases. The [ADRs](../adr/) hold the reasons behind the decisions that are hard to reverse, and [GLOSSARY.md](../../GLOSSARY.md) holds the domain terms.

## Constraints

- Local Docker only, no real cloud. GitHub's free services count as the cloud: Actions, Pages, GHCR, Releases.
- Nothing runs 24/7.
- In-demand tools first, heavy is fine, free or local only.
- Everything works locally without GitHub.

## Data

| Source                                      | Kind                        | Notes                                                                                 |
| ------------------------------------------- | --------------------------- | ------------------------------------------------------------------------------------- |
| Go payments service plus simulator          | synthetic, OLTP in Postgres | fixed seed, plants labelled fraud, follows the scenario calendar                      |
| ECB euro FX reference rates                 | real, batch                 | free, no key, daily on TARGET working days, `eurofxref-daily.xml` and `-hist.xml`     |
| Coinbase public WebSocket (`market_trades`) | real, streaming             | no key, 8 unauthenticated messages per second per IP; Kraken WebSocket v2 as fallback |

- Synthetic multi-currency payments convert with the real ECB rates.
- The market feed is an external feed: when Coinbase and Kraken are both unreachable, the run marks the source degraded and stays green. All streaming tests use the CDC stream, which the repo controls.
- The public site shows no price data from the market feed, only pipeline performance (events per second, lag, latency, freshness), until the Coinbase and Kraken market data terms are read and allow more. Raw trades exist only inside a run.

### Scenario calendar

The simulator plans dated scenarios. The daily `p` run meets them in calendar order, and the e2e tests can force any one. Each has a test of its expected outcome.

| Scenario                                                   | Expected outcome                                                                                                  |
| ---------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| Schema evolution (planned migration, e.g. add `device_id`) | flows through CDC, schema registry (BACKWARD), Iceberg schema evolution and dbt contracts; consumers keep working |
| Breaking schema drift (type change, dropped column)        | caught: registry rejects it, contract check fails, OpenMetadata flags the change, the day is quarantined          |
| Late data                                                  | lands in the right business day, no double counting                                                               |
| Duplicates                                                 | deduplicated, idempotent loads                                                                                    |
| External feed outage                                       | source shown degraded, run stays green                                                                            |
| Merchant re-categorised                                    | `dim.merchant` gets a new SCD2 row; reports show each payment under the category valid at payment time            |
| Fraud ring                                                 | caught by rules and/or model, compared against labels                                                             |
| Feature drift                                              | Evidently report flags it                                                                                         |

## Layout

The top level splits by ownership, using the lifecycle and undercurrents of _Fundamentals of Data Engineering_ (Reis and Housley): generation, producer, consumer and undercurrents, as [GLOSSARY.md](../../GLOSSARY.md) defines them.

Each leaf folder stands for one repo in a real data platform: one owning team, one toolchain, its own sub bakebook and its own tests. The folders above the leaves only group repos by ownership, like teams in a GitHub org. Versioning and release stay one process for the whole repo.

- A Python leaf is its own project, with its own `pyproject.toml`, lockfile and environment; there is no uv workspace.
- It uses another leaf's code only as a declared dependency, through a path source under `[tool.uv.sources]`, for example `data-kit = { path = "../data-kit", editable = true }`. Never through `sys.path`, `pythonpath` or a relative import.
- Leaves that are not Python depend on each other only through data contracts (tables, topics, APIs).
- Not built yet: the P0 code still runs from the root project with `pythonpath = ["."]`, and `bakelib_next/` is a uv workspace member. A follow-up moves it to this layout.

No numbers at the top level. Inside `producer/`, numbers give the real order (ingestion, transformation, serving), which alphabetical sorting would scramble. A `storage/` folder is added only when it has content of its own: buckets and topics are Terraform in the platform (see "Platform config"), and table definitions live with the job that writes them.

Data contracts sit at the two boundaries: generation to producer (CDC and event contracts) and producer to consumer (data product contracts).

One language per component, each where it fits best; the README has a "why this language here" table.

```
consumer/
   ml/                     Python: Flyte workflows, fraud model training, scoring service, Evidently drift, LanceDB embeddings
   site/                   TypeScript: Astro static site, DuckDB-WASM in-browser SQL, Observable Plot charts
   text2sql/               Python: Text-to-SQL eval harness
generation/
   payments-service/       Go: payments API (create, refund, settle) on Postgres, OpenTelemetry, simulator, scenario calendar
producer/
   1-ingestion/
      batch-ingest/        Python: Spark, ECB to raw Iceberg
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
   platform/               HCL + YAML: Compose profiles, Terraform projects core/, streaming/, observability/, images.yaml and its Python mirror; core/ (Python) brings the core up and sets it up; stores/<name>/ holds each object store's Compose fragment and adapter; stages/<name>/ holds each stage's Compose profile and its jobs
   security/               secrets.yaml: every secret by name and purpose
bakelib_next/              Python: generic bake code meant to port to bakefile's bakelib
```

- Flyte lives with the ML team in `consumer/`, folder `ml/`; Airflow in `undercurrents/` drives the platform.
- The scoring service closes a loop: the Go service in `generation/` calls it at payment time.
- Spin-up order: `undercurrents/platform`, `generation`, `producer` 1, 2, 3, `consumer`. `bake e2e` encodes it and the README diagram shows it.
- Security holds only the secrets list (`undercurrents/security/secrets.yaml`) so far; CI scanning is `.github/workflows/security.yml`; the rest has no folder yet: pinned actions, secrets in GitHub Environments, PII tags in OpenMetadata, the masker and its boundary test.

Languages: Go, Java, Python, TypeScript, SQL, HCL. Rejected: Scala (fading for Spark, removed from Flink 2.0's APIs); Rust (absent from data engineering postings, and Java covers the connector).

## Stack by lifecycle stage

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
| Serving                                    | Astro static site with DuckDB-WASM and Observable Plot, on GitHub Pages                              | Observable Framework, Quarto                                                 |

### Version matrix

Proposed from the P0 fact check. The P0 spike pins the final set in the versions file (images by digest, plus the Iceberg jars), which is then the only source of versions.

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

The images of stages 1, 3, 4 and 5 (Kafka, Debezium, a schema registry, Flink, Redis, OpenMetadata, OpenSearch, Ollama, Feast, Prometheus, Grafana) are pinned in the versions file only so that P0 can measure each stage's memory; each phase confirms or changes its own at phase start. The schema registry is Apicurio Registry until the P2 decision (see the roadmap's open questions).

## Platform config

Compose starts the containers; Terraform creates what lives inside them once they are up.

| Project                            | Applied in                  | Creates                                                                                                                               |
| ---------------------------------- | --------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| `platform/terraform/core`          | every stage, before its own | buckets (the `hashicorp/aws` provider against the store's S3 endpoint, so any S3 store works); Postgres roles for Airflow and Polaris |
| `platform/terraform/streaming`     | stage 1                     | Kafka topics, DLQ topics and ACLs; OLTP Postgres roles, Debezium's replication role                                                   |
| `platform/terraform/observability` | stage 5                     | Grafana data sources, dashboards and alerts                                                                                           |
| none                               | stages 2, 3, 4              | Spark and dbt create their own tables; nothing else to provision                                                                      |

- Not in Terraform, as idempotent `bake` steps: store users, policies and STS roles (store-specific, behind the object store's adapter: RustFS's admin API, SeaweedFS's IAM config), and Polaris's catalog, namespaces, principals and grants (through its REST API; Apache's Terraform provider has no release yet, and the one community provider is too young for the daily run).
- One project per stage, each with its own state, so a stage only plans what its services own. A single project would try to recreate Kafka topics during the batch stage, with no Kafka running. No `-target`.
- State lives in the object store through the S3 backend (`bkt-<env>-pay-tfstate-<suffix>`, path-style, AWS checks skipped, locking with `use_lockfile`), so it travels with the store's volume: stage handoff, `--from p` and fixtures carry it without extra steps. `bake` creates the state bucket with one CLI call before the first `init`.
- `apply` runs every time and is a no-op when nothing changed. Kafka is not carried between runs, so the streaming project recreates its topics each run.
- No folder per environment: `d`, `n` and `p` have the same resources and differ in data volume and stages, which `bake` sets. Each environment's state is already separate (its own object store). If a real difference appears, it becomes a variable with `d.tfvars`, `n.tfvars`, `p.tfvars` chosen by `ENV`.

## Naming

Infrastructure names follow `<resource-type>-<env-code>-<description>` from Google's Security Foundations Blueprint. Names used inside SQL or Kafka follow that system's own convention instead, as real platforms do, so identifiers need no quoting.

| Resource                           | Pattern                                             | Example                                                                      |
| ---------------------------------- | --------------------------------------------------- | ---------------------------------------------------------------------------- |
| Bucket                             | `bkt-<env>-<domain>-<prefix>[-<platform>]-<suffix>` | `bkt-p-pay-raw-k3f9`, `bkt-p-pay-log-airflow-k3f9`, `bkt-d-pay-tfstate-k3f9` |
| Store user, Polaris principal      | `sa-<description>`                                  | `sa-spark`, `sa-trino`                                                       |
| Postgres role                      | `sa_<description>`                                  | `sa_debezium`, `sa_airflow`                                                  |
| Kafka topic                        | `<domain>.<source>.<entity>.v<n>`                   | `pay.cdc.transactions.v1`, `pay.cdc.transactions.v1.dlq`                     |
| Polaris catalog, Iceberg namespace | domain, data prefix                                 | `pay`; `raw`, `int`, `stg`, `fact`, `dim`, `mart`                            |
| Iceberg table                      | `<prefix>.<name>` (see "Data prefixes")             | `raw.oltp_payments`, `fact.payment`, `dim.card`                              |
| Grafana folder                     | readable title                                      | `Payments Streaming`                                                         |

- The env code is in bucket names only. Catalog, namespace and topic names stay the same in every environment, so dbt models and Flink jobs need no per-environment names.
- The 4-character suffix is fixed in config, not Terraform's `random_id`: a random suffix would change if state were lost and would break fixtures and the determinism test.
- Env codes in bucket names are possible because no environment copies another's files (see "Environment data").

## Data prefixes

The decision and its reasons are in [ADR 0006](../adr/0006-data-prefixes-on-every-surface.md). Medallion (bronze, silver, gold) stays as the concept in docs and diagrams; every name uses one closed set of data prefixes.

| Prefix | Medallion      | What it holds                                             | SSOT              | Rebuildable  |
| ------ | -------------- | --------------------------------------------------------- | ----------------- | ------------ |
| `raw`  | bronze         | data as landed: append-only, never rewritten              | yes, for rebuilds | no           |
| `int`  | between layers | intermediate working data, audit builds, quarantined rows | no                | yes, expires |
| `stg`  | silver         | conformed per source entity: typed, deduped, 3NF          | yes               | from `raw`   |
| `fact` | gold           | Kimball facts, one stated grain each                      | yes               | from `stg`   |
| `dim`  | gold           | Kimball dimensions, SCD2 where history matters            | yes               | from `stg`   |
| `mart` | gold           | derived, ready to use: wide tables, features, site tables | no                | yes          |
| `log`  | none           | ops logs (Airflow, services)                              | no                | not needed   |
| `exp`  | none           | data packaged to leave the platform (the public site)     | no                | yes          |
| none   | none           | platform config: `tfstate`                                | n/a               | n/a          |

SSOT test: prefix in {`stg`, `fact`, `dim`}. Everything else is derived and rebuildable by definition, with no doc lookup.

### Rules

1. One convention on every surface. The namespace carries the prefix and the table name does not repeat it (`fact.payment`, full name `pay.fact.payment`). Outside the catalog, where there is no namespace (site Parquet, DuckDB), the name is `<prefix>__<name>` (`mart__fraud_daily`).
2. Closed set. A new prefix joins only with a policy row (retention, writers, readers) that no existing prefix covers. Reuse over invent. `exp` joins because the public site is a real outbound flow.
3. SSOT by placement. Only the owning pipeline's principal can write to `stg`, `fact` and `dim` (Polaris grants), so a hand-made table cannot become SSOT. Promotion means rebuilding it as a dbt model through a PR, never renaming it in place.
4. Every `stg`, `fact` and `dim` table has a dbt model contract, an owner, a description and column descriptions. A CI check fails on any table outside the six namespaces or any SSOT table missing these.
5. Metadata columns on every table: `_business_date`, `_loaded_at` (UTC), `_source`.

### Date and time

1. A column ending in `_at` is a timestamp in UTC; a column ending in `_date` is a calendar day.
2. `<stem>_tz` holds the zone for `<stem>_at`. An entity's own zone is `tz` on its table.
3. Zones are strings with IANA names (`Asia/Bangkok`), never offsets. Times use native types, never strings or epoch numbers. A source that sends only an offset keeps it as `<stem>_utc_offset_min`.
4. A leading `_` marks platform metadata (`_loaded_at`, `_business_date`, `_source`).
5. A business day is a UTC calendar day. A local cut-off, if one is ever needed, takes its zone from config.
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
| `fact.fx_rate_daily`                                                              | periodic snapshot: one row per currency per TARGET day                           | dbt             |
| `fact.fraud_alert`                                                                | one row per alert raised, by Flink rule or model                                 | Flink (stage 1) |
| `mart.fraud_daily`, `mart.merchant_risk`                                          | wide, prejoined tables for the site and Text-to-SQL                              | dbt             |
| `mart.card_features`                                                              | streaming and batch card features (Feast offline source)                         | Flink, dbt      |

- SCD2 in use: the scenario calendar re-categorises a merchant (new risk category). Fraud by merchant category then reports each payment under the category valid at payment time, not today's. The scenario has a test.
- Buckets, one per prefix (local buckets cost nothing, and each is a unit of policy): `bkt-<env>-pay-raw-<suffix>`, `-int-`, `-stg-`, `-fact-`, `-dim-`, `-mart-`, plus `-mart-ml-` for model files and drift reports, `-log-airflow-`, `-exp-site-`, and `bkt-<env>-pay-tfstate-<suffix>`. Each namespace's location is its prefix's bucket.
- dbt: `models/stg/`, `models/int/`, `models/dim/`, `models/fact/`, `models/mart/`, with a `generate_schema_name` override so the folder is the namespace, unchanged in every environment.

## Data quality

One tool per layer.

| Layer                                              | Tool                                                  | Catches                                 |
| -------------------------------------------------- | ----------------------------------------------------- | --------------------------------------- |
| Producer and consumer boundary (Kafka topics, CDC) | datacontract-cli (Open Data Contract Standard)        | schema and meaning broken at the source |
| `raw` tables (Spark output)                        | Great Expectations (GX Core)                          | bad raw data; gates write-audit-publish |
| `stg`, `fact`, `dim` (SSOT)                        | dbt tests, dbt unit tests, model contracts (required) | broken transform logic                  |
| `mart`                                             | dbt tests                                             | broken derived tables                   |
| Over time                                          | OpenMetadata profiler and test suites                 | freshness, volume, anomaly trends       |
| ML features                                        | Evidently                                             | feature and prediction drift            |

Write-audit-publish, so a failure leaves prod at yesterday and the site shows the day as quarantined:

- `raw`: Spark writes the new business day to an Iceberg branch, GX runs on the branch, and only a pass fast-forwards it into `main`. A failed branch is kept for inspection.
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

- Repo: Steering files (`AGENTS.md` and what it points to) from bakefile's Factory.
- Text-to-SQL eval: golden questions against Trino and the semantic layer.
    - Ollama with a small cached model on every CI run, after heavy services stop.
    - Claude baseline on manual dispatch, key in the `p` GitHub Environment behind approval.
    - Eval with and without OpenMetadata context (descriptions, glossary, PII tags; PII columns never shown to the model).
    - Scores published on the site.
- MCP: a Python MCP server over metrics, lineage and freshness, plus OpenMetadata's built-in MCP server.
- ML: Flyte runs the fraud model (trained on Feast point-in-time features, scored against the simulator's labels), LanceDB embeddings, Evidently drift, and the Text-to-SQL evals. Whether Flyte stays is an open question in the [roadmap](roadmap.md).
- Real-time scoring: the Go service calls a Python scoring service at payment time, which reads online features from Redis. The site shows scoring latency. Cut line if P4 runs long: offline only.
- The site compares Flink rules and the ML model against true fraud labels.

## bake

- Root bakebook: `PythonSpace`, `MetaBakebook`, `BaseFactory`, `LocalMarkdownTrackerFactory`, `ZervFlowFactory`, `SecurityGitHubActionsSpace`, managed `ci.yml`, `cd.yml` and `security.yml`.
- Each leaf folder of the tree is a SubBakebook with its own environment; `bake foreach lint` and `bake foreach test` cover them. A stage folder can be a nested MetaBakebook.
- Root commands: `e2e`, `state`, `site`, `dlq`, `up` and `fixtures`. P0 adds `down`, `conformance`, `measure`, `github-settings` and `check-archived-repos`.
- `bakelib_next/`: code meant to port to bakefile's `bakelib`, under five rules:
    1. Generic only: nothing project-specific hard-coded (no `pay`, env codes or repo names); everything comes in as parameters.
    2. Imports only `bake`, `bakelib` and its own dependencies, never this repo's code. This is a convention that review keeps; no lint check enforces it.
    3. Its own tests, inside the folder, so they move with it.
    4. Its own Python project, linked by a path source like any other leaf (see "Layout") and imported as `bakelib_next`, so porting is moving the folder and changing the dependency.
    5. A stable module moves to bakefile as its own PR; after the release, it is deleted here and the bakefile pin bumped.
- Pinned to bakefile 0.0.105 or later, the first release with every class above.
- Plain commands in the bakebooks first. A Compose, JVM (Gradle) or Terraform Space goes to the bakefile backlog only after the same pattern has repeated here, so this project does not turn into a second one.

## Running end to end

The whole platform at once needs about 25 to 30 GB of memory, which fits neither a GitHub runner (16 GB) nor a default Docker Desktop VM. So the only run mode is staged, locally and in CI alike ([ADR 0004](../adr/0004-staged-runs-with-independent-deterministic-stages.md)).

A stage is a group of services that must run at the same time because they talk to each other. It does one step of the business day, writes its outputs to shared storage, and stops. Each stage is one Compose profile, one `bake e2e --stage <name>` entry point, and one CI job.

| Stage                       | Runs                                                                                                                            | Reads                                                       | Writes                                                                          |
| --------------------------- | ------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------- | ------------------------------------------------------------------------------- |
| 0. env data (`n`, `d` only) | read-only copy of `p`'s store and Postgres, replicator or masker                                                                | `p`'s latest snapshot                                       | OLTP history, `raw.*`, the day's OLTP writes to replay in stage 1               |
| 1. streaming                | Postgres, Go service plus simulator, Kafka, Debezium, schema registry, Flink, Java market connector, Redis plus scoring service | yesterday's state and model; in `n` and `d`, stage 0's copy | `raw.oltp_*`, `fact.fraud_alert`, `mart.card_features`, DLQs, streaming metrics |
| 2. batch                    | Spark, Trino, dbt                                                                                                               | `raw`, ECB rates                                            | `stg`, `dim`, `fact`, `mart`, quarantine tables, write-audit-publish results    |
| 3. catalog                  | OpenMetadata, OpenSearch                                                                                                        | tables, dbt artifacts, lineage events                       | catalog snapshot, profiler and quality results                                  |
| 4. AI                       | model training, Feast, Ollama                                                                                                   | `fact`, `dim`, `mart`, catalog snapshot                     | new model, drift report, Text-to-SQL scores                                     |
| 5. observability and site   | Prometheus, Grafana, Astro site build                                                                                           | everything above                                            | dashboards, built site                                                          |

- Core services run under every stage: the object store, Polaris and its Postgres, Airflow (from P1). Airflow orchestrates the work inside a stage; `bake` sequences the stages.
- Memory target: each stage peaks at 8 GB or less (Spark in local mode, one Flink JobManager and TaskManager, single-node Trino, Airflow `LocalExecutor`, capped heaps). A stage over the target splits. `bake measure --stage <name>` enforces it: it starts the stage's services on the core, samples `docker stats` about every 3 seconds while they sit idle (`--idle-seconds`, default 30) and then under the stage's work (a smoke workload for stages without pipelines), writes the idle, workload and total peaks to `measurements/<stage>.json` and fails when the total peak is over the budget (`--budget-gb`, default 8). `.github/workflows/measure-stages.yml` measures every stage on `ubuntu-24.04-arm`; `cd.yml` runs it on the weekly schedule and on manual dispatch.
- P0 measured every stage well under 8 GB (local Docker on an arm64 Mac, 2026-12-12; total peak, core included): streaming 3.0 GB, batch 2.5 GB, catalog 3.8 GB, AI 1.1 GB, site 1.8 GB. None needs a split yet. The AI figure leaves out the Ollama model and the training tool, so P4 re-measures it first; each phase re-measures its own stage under real load.
- Streaming runs as a bounded job: Flink processes the day's CDC and stops with `--drain` to a savepoint, so Iceberg commits stay exactly-once. Event-to-alert latency is real and measured, but streaming does not run beside batch.
- Real-time scoring in stage 1 uses the model trained in stage 4 the day before, as in production.
- Day 1 has no model: stage 1 raises alerts with the Flink rules only until stage 4 has trained the first model, and the site marks those days as rules only.
- Stage 0 runs only in `n` and `d`. In `p`, stage 1 creates the day's data itself: the simulator writes the OLTP, and Debezium and Flink land it in `raw`. ECB rates are pulled in stage 2.
- Order inside a stage: Compose up, `terraform apply` for `core` then the stage's own project (if any), pipelines, Compose stop.
- `bake up <stage>` starts the core plus one stage from the last state, for working on one part without the rest.

### Handoff between stages

Everything a stage writes ends up as files in a few Docker volumes:

- The object store's volume: Iceberg data and metadata files, site exports, reports, models, Terraform state.
- Polaris's Postgres volume: the catalog (which tables exist, their current snapshot).
- A `pg_dump` of the OLTP Postgres and the simulator's position (seed, calendar date).

Locally the core services stay up and the volumes stay on disk, so nothing moves. In CI a job stops the services, tars the volumes and uploads them as an Actions artifact; the next job restores them and starts on top (`bake pack-state` and `bake unpack-state`, run by `.github/workflows/deploy-env.yml`). Services are always stopped (or dumped) before their files are copied, so the copy is consistent. Kafka, Flink checkpoints and OpenSearch are not carried: each finishes inside its own stage.

### Stages run on their own

A stage needs only its inputs, not the stage before it. Input comes from one of three places:

| Source     | What                                                                                             | Used by                                                  |
| ---------- | ------------------------------------------------------------------------------------------------ | -------------------------------------------------------- |
| Chain      | the previous stage just ran                                                                      | `bake e2e`, deploys, the daily run                       |
| Last state | `p`'s release asset or local `./.state/`                                                         | `bake up <stage> --from p`, local work on realistic data |
| Fixture    | a small boundary snapshot per stage, generated from the seed (a few business days, small volume) | PR checks, fast stage tests                              |

- Each stage boundary is a contract: a defined set of Iceberg tables and schemas, the same ones the data contracts describe.
- `bake fixtures refresh` reruns the chain on the seed and saves fresh boundary snapshots. Full e2e always runs the real chain, so a stale fixture cannot hide a break for long. Fixtures are assets of a `fixtures` release, listed in a committed manifest (name, sha256) and cached in a gitignored folder; no data file is committed.
- Fixtures prove the logic; volume-dependent results (performance, drift, model quality) come from the chain on real state.

### Determinism

A stage's output depends only on its input snapshot, the business day and its config. Running it in the chain or alone on the same input gives the same table contents (not identical files).

| Source of difference                        | Rule                                               |
| ------------------------------------------- | -------------------------------------------------- |
| Wall-clock time                             | the business day is passed in; no `now()` in logic |
| Randomness (simulator, training, sampling)  | fixed seeds                                        |
| Kafka arrival order, Flink processing time  | event time and watermarks only; dedup keys         |
| Live market feed                            | external, excluded from comparisons                |
| LLM answers                                 | temperature 0; scores compared within a tolerance  |
| Iceberg snapshot IDs, file names and layout | compare table contents, not files                  |

A determinism test runs the chain, saves each boundary, reruns each stage alone on its saved input and asserts the outputs match.

### State between runs

- Each run is one business day, loaded incrementally and idempotently.
- Business day rule: the simulated date is the real date (ECB publishes only on real TARGET days). A missed day is caught up on the next run, one day at a time.
- The state is the same set of volumes as the stage handoff: the object store, Polaris's Postgres, the OLTP `pg_dump` and the simulator's position. The next run restores the dump and Debezium streams only new changes (snapshot mode `no_data`), so old rows are not re-emitted.
- State store with two backends, chosen by `STATE_BACKEND`: `local` (default, files in `./.state/`, or `STATE_LOCAL_DIR`) and `github-release` (CI: assets of the `state` release, a prerelease never marked latest, through `gh`). The generic store is `bakelib_next/src/bakelib_next/state_store.py`; `bakefile.py` packs and unpacks the state volumes for it.
- Commands: `bake state push --label <business day>` packs the volumes into one snapshot `state-<env>-<number>-<business day>.tar.gz`; `bake state pull` replaces the volumes with the newest snapshot, or deletes them when there is none, so the run rebuilds from the seed; `bake state list`; `bake state rollback [--to <snapshot>]` drops the snapshots newer than the previous one (or the named one), so the next pull restores it; `bake state reset` drops every snapshot. Rollback and reset take `--dry-run`.
- A `p` run is `bake state pull`, `bake e2e --business-day <day> --catch-up`, `bake state push --label <day>`. `--catch-up` first runs each business day after the newest snapshot's label, one day at a time.
- Only `p` keeps state as a release asset, in one `state` release ([ADR 0003](../adr/0003-ephemeral-ci-platform-with-p-only-state.md)). `p` is always protected: each push keeps the newest 3 snapshots, and `bake state rollback` restores an older one, so a bad run (from `main` or a `deploy-p` PR) never forces a rebuild from the seed.
- Size cap: rolling window of detailed data (for example 90 business days, set from P1's measurement), `fact` and `dim` aggregates kept, Iceberg snapshot expiry and compaction before saving.

## Images

- One versions file, `undercurrents/platform/images.yaml`, lists every image as `name:tag@digest` plus the Iceberg jar versions. Compose reads image names from a `bake`-generated env file, so local runs and CI pull the same digests.
- `bake images-env` writes the gitignored `undercurrents/platform/.env.images`, one `IMAGE_<KEY>=<IMAGE_REGISTRY>/<repository>:<tag>@<digest>` line per image, where `<repository>` is the upstream path as `images.yaml` writes it (`ghcr.io/wislertt/e2e-data-platform-in-a-box/apache/polaris:1.9.1@sha256:...`) and `<KEY>` is the `images.yaml` key in upper snake case. Compose services name their image only as `${IMAGE_<KEY>}`; a test fails on any other `image:`. `IMAGE_REGISTRY` defaults to the GHCR mirror and can point at another registry, such as a local one; an empty `IMAGE_REGISTRY=` names each image by its pinned upstream ref, for a machine before the mirror has run.
- A mirror job (`.github/workflows/mirror-images.yml`, running `bake mirror-images`, before the compat and deploy jobs of every `ci.yml` and `cd.yml` run) copies each image, all architectures, to public GHCR with `crane copy`, keeping the upstream path and digest. It pulls from Docker Hub anonymously and only for digests not yet on GHCR, so a Renovate bump is a handful of pulls, well under the 100 per 6 hours. Every other job pulls from GHCR with `GITHUB_TOKEN`; a pulled upstream tag or a Docker Hub limit cannot break the daily run.
- The images total more than the 10 GB Actions cache, so each job pulls only its own stage's images, after a step that deletes the runner's preinstalled toolchains.
- Image-heavy jobs run on `ubuntu-24.04-arm`, pinned (same architecture as the Mac, 46 GB free before cleanup). `ubuntu-latest` is 26.04 with Docker 29, whose containerd image store roughly doubles image disk; moving to 26.04 needs the storage driver set. Light jobs (lint) stay on `ubuntu-latest`.
- Renovate (`.github/renovate.json5`) bumps digests and patch tags in one batched weekly PR against `develop` (a custom regex manager for `images.yaml`) and the runner label (its `github-runners` datasource). A minor or major tag waits for a tick on the Dependency Dashboard, since it can break the proven version matrix. `bake update` owns every other version, so Renovate's other managers are off.
- Dead dependencies: Renovate's `abandonments:recommended` preset lists packages with no release for a year, and `bake check-archived-repos` (`.github/workflows/dependency-health.yml`, on `cd.yml`'s weekly schedule and manual dispatch) looks up the GitHub repo behind each entry of `images.yaml` (its `upstreams` map) and opens a `.tracker/backlog/` issue, through a PR, for each archived one. Renovate alone misses images outside Docker Hub, and a repo archived soon after its last release.

## Swappable components

Any component can die (MinIO's community edition did), so each is swappable from day one ([ADR 0007](../adr/0007-swappable-components-behind-protocol-seams.md)).

- Components meet through standard protocols, never product-specific features: S3, Iceberg REST, the Kafka protocol, JDBC, OTLP. A product-specific feature is allowed only behind that component's adapter, and the README lists it as migration debt.
- One setting picks the option, for example `OBJECT_STORE=rustfs|seaweedfs`: its Compose service, config fragment and adapter steps.
- One conformance test per protocol runs against every option. For S3: buckets, conditional writes (Terraform locking), STS, a Polaris write and read. `bake conformance` runs it (`tests/conformance/`) on a throwaway core.
- One primary option runs the daily chain and is the only one that produces fixtures. Backups run in the compat job (`.github/workflows/compat.yml`) on every PR, every push to `main` and the weekly schedule; the same job runs the primary's conformance suite.
- Backups: the object store in P0 (SeaweedFS, whose STS passes conformance with a named role from its advanced IAM config; the README lists what a switch changes). Each other component's backup is decided at its phase start: catalog in P1 (Lakekeeper a likely candidate), schema registry in P2. The rest keep the protocol seam with no second option until there is a reason.

## Environments and CI

Conventions from bakefile and gcp-landing-zone (zerv shared workflows).

| Env | Data                                                                                     | Runs                                                                                           | Site  |
| --- | ---------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- | ----- |
| `d` | masked from `p` on every deploy (`--scale 0.1`), final state as a 7-day Actions artifact | PR code, small volume, no AI stage                                                             | `/d/` |
| `n` | replicated from `p` on every deploy (`--scale 1`), 7-day Actions artifact                | milestone candidate, all stages, write-audit-publish; `stg`, `dim`, `fact` compared with `p`'s | `/n/` |
| `p` | persistent release-asset snapshot, always protected; the simulator writes here           | milestone code on `main`; GitHub Environment with required approval, holds the Claude key      | root  |

- Locally `ENV` defaults to `d` (bakelib's lowest priority) with the local backend. Custom `BaseEnv` with `("d", "n", "p")` and one Env Bakebook each.
- Pages uses the `gh-pages` branch deploy mode so `/d/` and `/n/` can live beside the root.
- `gh-pages` is one orphan commit. `bake publish-site` replaces only its env's folder (the root for `p`, keeping `d/`, `n/` and `CNAME`), writes `.nojekyll`, and force-pushes that branch alone with a lease, so a deploy of another env in between is retried, not lost.
- GitHub settings (labels, rulesets, Pages mode, the `d`, `n` and `p` environments, the approval on `p`) come from an idempotent `bake` task with `gh` and a dry run, kept in `bakelib_next/`.

### Branches and deploys

- `main` holds only milestones. `develop` branches from `main`, features branch from `develop` and squash-merge into it. At a milestone, `develop` squash-merges into `main`, is deleted, and is recreated from `main`, so the two never need syncing.
- A milestone is a phase cut line (P0 to P4), one squash commit and one release on `main`. A phase split into two specs may add a sub-milestone.
- Every branch opens a PR at once, so CI runs on it. A `deploy-d`, `deploy-n` or `deploy-p` label deploys that PR's code to the environment and holds the zerv env lock until the PR closes or loses the label. A push to `main` deploys `d`, `n` and `p`.
- `deploy-p` speeds up the early work and is removed once things settle; `deploy-d` and `deploy-n` stay.

### Secrets

- P0 needs no secrets: the mirror pulls anonymously and every other job uses `GITHUB_TOKEN`.
- Every secret the repo will need is named in one file, [`undercurrents/security/secrets.yaml`](../../undercurrents/security/secrets.yaml), read as environment variables, with its purpose: an optional Docker Hub token, the Claude key (P4). That list is the seam for the bakefile backlog item "Secrets from one source: Bitwarden": when it lands, Bitwarden fills those variables, with one seed secret in GitHub.

### Environment data

`p`'s data is treated as real (card numbers, names, emails in the OLTP), as in a real business. `n` sits inside the sensitive data boundary with real data; `d` sits outside it with masked data ([ADR 0005](../adr/0005-n-replicated-d-masked-from-p.md)).

- Only sources are copied: the OLTP history and the `raw` tables. Everything downstream (`stg`, `dim`, `fact`, `mart`, model) is rebuilt by the environment's own pipelines, which also tests them. No file-level copy, so Iceberg paths never point across environments.
- Stage 0 (env data): the `n` or `d` job restores `p`'s snapshot into a second, read-only object store and Postgres (the "production account"), runs the replicator or masker into its own empty stores, stops the read-only copy, then runs the normal stages. The `d` and `n` jobs run in parallel: both read `p`, neither waits on the other.
- In `n` and `d`, stage 1 has no simulator: the latest business day's OLTP writes from `p` are replayed into the environment's Postgres, so Debezium and Flink see real traffic.
- The first `n` and `d` runs rebuild everything from the copied `raw` with a full refresh; P1 measures that time.

Replicator (`p` to `n`): a faithful copy, unmasked.

Masker (`p` to `d`):

- Driven by the data contracts: the fields marked PII decide the method per column, so masking follows the governance metadata instead of a separate list.
- Same schema, joins intact: card numbers get deterministic tokenization (same card, same token, so joins and fraud features still work); names and emails get seeded Faker values; amounts and timestamps stay real so fraud patterns survive.
- Sampling keeps whole customers with all their cards and transactions (referential integrity).
- Boundary test: after masking, scan `d` for any of `p`'s raw card numbers or emails; a hit fails the run.

### Scale and stress runs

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

Only `ci.yml` (PR opened, pushed or reopened) and `cd.yml` (push to `main`, manual dispatch, schedules) start work; every other workflow is `workflow_call` only and runs as one of their jobs. The exceptions keep their own trigger: `semantic-pull-request.yml` (the PR title), `security.yml` (gitleaks and Trivy on every push and daily, managed by bakefile) and `pr-unlock.yml` (releases the env lock when a PR closes or loses its label). Both callers run one concurrency group without cancel, so a newer push waits and never stops a deploy between pushing `p`'s state and the site. A label added to a PR takes effect on its next push or a rerun.

| Trigger                                    | Runs                                                                                                                               |
| ------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------- |
| PR, no label                               | `bake foreach lint`, unit tests, dbt on DuckDB, each changed stage alone on its fixture (path filters), the mirror, the compat run |
| `pre-release` label                        | zerv pre-release version, GHCR images with the pre-release tag                                                                     |
| `deploy-d` / `deploy-n` / `deploy-p` label | full e2e of the PR's code into that env, holding the zerv env lock until the PR closes or is unlabelled                            |
| push to `main` (a milestone)               | semantic-release version, GHCR images, the mirror, the compat run, deploy `d`, `n`, `p`                                            |
| daily schedule                             | `p`'s next business day on `main`'s code, state snapshot, site                                                                     |
| manual dispatch                            | any of the above, plus the Claude baseline and stress runs (`scale`, `rate` inputs)                                                |
| weekly schedule                            | compat run of backup options, dead-dependency check, image mirror catch-up, stage measurement                                      |

GitHub disables scheduled workflows after 60 days without repo activity; accepted, the site shows the last run date.
