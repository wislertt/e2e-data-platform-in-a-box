# e2e-data-platform-in-a-box: plan

Status: needs-triage

Agreed in a grilling session on 2026-12-11, revised the same day after a job market and feasibility review, then for Terraform layout, naming, data prefixes and how `d` and `n` get data from `p`, then P0 in a second grilling (object store, swappable components, branch model, images, secrets). Undecided items are under "Open questions".

Copied from the agent-home wiki into this repo. PR 02 (spec at `.tracker/active/docs-platform-docs/`) splits it into `README.md`, `docs/reference/architecture.md`, `docs/adr/` and `GLOSSARY.md`, and trims this file to the roadmap (see "Where this plan goes"). P0 is planned PR by PR in `p0/spec.md`.

## Goal

A portfolio and learning repo: an end-to-end batch and streaming data platform for payments. One command brings it up in local Docker. CI runs it end to end, deploys a static site, then tears it down, for $0. The repo is AI-native. Fraud detection, real-time and batch, is the thread through every part.

Constraints:

- Local Docker only, no real cloud. GitHub's free services count as the "cloud": Actions, Pages, GHCR, Releases.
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
- The market feed is an optional external feed: when Coinbase and Kraken are both unreachable, the run marks the source degraded and stays green. All streaming tests use the CDC stream, which we control.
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

## Components and languages

One language per component, each where it fits best. The README carries a "why this language here" table.

The top level splits by ownership, using the lifecycle and undercurrents of _Fundamentals of Data Engineering_ (Reis and Housley):

- `generation/`: source systems, owned by "another team" in real life.
- `producer/`: the data platform, turning generated data into data products. Not a Kafka producer; the glossary says so.
- `consumer/`: what uses the data products.
- `undercurrents/`: what runs under all three, platform services included.

No numbers at the top level. Inside `producer/`, numbers give the real order (ingestion, transformation, serving), which alphabetical sorting would scramble. `storage/` is added only when it has content of its own: buckets and topics are Terraform in the platform (see "Platform config"), table definitions live with the job that writes them.

Data contracts sit at the two boundaries: generation to producer (CDC and event contracts) and producer to consumer (data product contracts).

```
consumer/
   ml/                     Python: Flyte workflows, fraud model training, scoring service, Evidently drift, LanceDB embeddings
   site/                   TypeScript: Astro static site + DuckDB-WASM in-browser SQL + Observable Plot (ADR 0008)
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
   platform/               HCL + YAML: Compose profiles, Terraform projects core/, streaming/, observability/, images.yaml
bakelib_next/              Python: generic bake code meant to port to bakefile's bakelib
```

- Flyte lives in `consumer/ml/` with the ML team; Airflow in `undercurrents/` drives the platform.
- The scoring service closes a loop: the Go service in `generation/` calls it at payment time.
- Spin-up order: `undercurrents/platform`, `generation`, `producer` 1, 2, 3, `consumer`. `bake e2e` encodes it and the README diagram shows it.
- Security has no folder yet: CI scanning, pinned actions, secrets in GitHub Environments, PII tags in OpenMetadata, the masker and its boundary test.

Languages: Go, Java, Python, TypeScript, SQL, HCL. Rejected: Scala (fading for Spark, removed from Flink 2.0's APIs); Rust (absent from data engineering postings, Java covers the connector).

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
| Serving                                    | Astro with DuckDB-WASM and Observable Plot on GitHub Pages (ADR 0008)                                | Evidence (classic Evidence froze in February 2026), Observable Framework     |

### Version matrix

Proposed from the P0 fact check and proved by the spike on `prototype/version-matrix`. Each component's PR pins its own images in `images.yaml` (images by digest, plus the Iceberg jars).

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

## Platform config (Terraform)

Compose starts the containers; Terraform creates what lives inside them once they are up.

| Project                            | Applied in                  | Creates                                                                                                                               |
| ---------------------------------- | --------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| `platform/terraform/core`          | every stage, before its own | buckets (the `hashicorp/aws` provider against the store's S3 endpoint, so any S3 store works); Postgres roles for Airflow and Polaris |
| `platform/terraform/streaming`     | stage 1                     | Kafka topics, DLQ topics and ACLs; OLTP Postgres roles, Debezium's replication role                                                   |
| `platform/terraform/observability` | stage 5                     | Grafana data sources, dashboards and alerts                                                                                           |
| none                               | stages 2, 3, 4              | Spark and dbt create their own tables; nothing else to provision                                                                      |

- Not in Terraform, as idempotent `bake` steps: store users, policies and STS roles (store-specific, behind the object store's adapter: RustFS's admin API, SeaweedFS's IAM config), and Polaris's catalog, namespaces, principals and grants (through its REST API; Apache's Terraform provider has no release yet, and the one community provider is too young for the daily run).
- One project per stage, each with its own state, so a stage only plans what its services own (a single project would try to recreate Kafka topics during the batch stage, with no Kafka running). No `-target`.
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
- Env codes in bucket names are possible because no environment copies another's files (see "Environment data"): Iceberg metadata holds absolute paths, so a file-level copy of `p` would point `d` at `p`'s buckets.

## Data prefixes

Medallion (bronze, silver, gold) stays as the concept in docs and diagrams. The names you see on every surface (bucket, namespace, table, dbt folder, export file) use one closed set of data prefixes, so a resource's class, and whether it is the single source of truth (SSOT), is readable from its name alone.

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

1. One convention on every surface. The namespace carries the prefix and the table name does not repeat it (`fact.payment`, full name `pay.fact.payment`). Outside the catalog, where there is no namespace (site Parquet, DuckDB, the site), the name is `<prefix>__<name>` (`mart__fraud_daily`).
2. Closed set. A new prefix joins only with a policy row (retention, writers, readers) that no existing prefix covers. Reuse over invent. `exp` joins because the public site is a real outbound flow.
3. SSOT by placement, not honour. Only the owning pipeline's principal can write to `stg`, `fact` and `dim` (Polaris grants), so a hand-made table cannot become SSOT. Promotion means rebuilding it as a dbt model through a PR, never renaming it in place.
4. Every `stg`, `fact` and `dim` table has a dbt model contract, an owner, a description and column descriptions. A CI check fails on any table outside the six namespaces or any SSOT table missing these.
5. Metadata columns on every table: `_business_date`, `_loaded_at` (UTC), `_source`.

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

### Applied to this domain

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

- SCD2 in use: a merchant is re-categorised (new risk category) by the scenario calendar. Fraud by merchant category then reports each payment under the category valid at payment time, not today's. The scenario has a test.
- Buckets, one per prefix (local buckets cost nothing, and each is a unit of policy): `bkt-<env>-pay-raw-<suffix>`, `-int-`, `-stg-`, `-fact-`, `-dim-`, `-mart-`, plus `-mart-ml-` for model files and drift reports, `-log-airflow-`, `-exp-site-`, and `bkt-<env>-pay-tfstate-<suffix>`. Each namespace's location is its prefix's bucket.
- dbt: `models/stg/`, `models/int/`, `models/dim/`, `models/fact/`, `models/mart/`, with a `generate_schema_name` override so the folder is the namespace, unchanged in every environment.

## Data quality: one tool per layer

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
- `stg`, `dim`, `fact`, `mart`: dbt builds the day into `int.wap__*` audit tables, dbt tests run there, and only a pass publishes into the target namespace. (Trino's support for writing to Iceberg branches is doubtful, so dbt does not rely on it.)

The site has a data quality page with each day's results by layer.

## Dead-letter queues (P2)

Record-level failures go to a dead letter, not silently dropped and not failing the whole run.

| Where                 | Bad record                          | Goes to                                                                                    |
| --------------------- | ----------------------------------- | ------------------------------------------------------------------------------------------ |
| Java market connector | malformed exchange message          | `pay.market.trades.v1.dlq` topic                                                           |
| Java DataStream job   | undeserializable or invalid event   | DLQ topic through a side output                                                            |
| Flink SQL rules       | rows failing validation             | DLQ sink table through a validation view (not `ignore-parse-errors`, which drops silently) |
| Spark `raw` ingest    | rows failing parsing or basic rules | `int.quarantine__<table>` Iceberg table with a reason column (7-day replay window)         |

- Correction to the drift scenario: Kafka Connect's DLQ settings apply to sink connectors only, and Debezium is a source connector. A breaking change at the source makes the registry reject the schema and the Debezium task fail. Detection is connector status monitoring plus the contract check, not a DLQ.
- Replay: `bake dlq replay <topic>` reprocesses dead letters after a fix.
- DLQ size and oldest-message age go to Grafana and the site; scenario tests assert the expected DLQ counts.

## AI-native

- Repo: Steering files (`AGENTS.md` and what it points to) from bakefile's Factory.
- Text-to-SQL eval: golden questions against Trino and the semantic layer.
    - Ollama with a small cached model on every CI run, after heavy services stop.
    - Claude baseline on manual dispatch, key in the `p` GitHub Environment behind approval.
    - Eval with and without OpenMetadata context (descriptions, glossary, PII tags; PII columns never shown to the model).
    - Scores published on the site.
- MCP: a Python MCP server over metrics, lineage and freshness, plus OpenMetadata's built-in MCP server.
- ML: Flyte (an open question) runs the fraud model (trained on Feast point-in-time features, scored against the simulator's labels), LanceDB embeddings, Evidently drift, and the Text-to-SQL evals.
- Real-time scoring: the Go service calls a Python scoring service at payment time, which reads online features from Redis. The site shows scoring latency. Cut line if P4 runs long: offline only.
- The site compares Flink rules and the ML model against true fraud labels.

## bakefile usage

- Root bakebook: `PythonSpace`, `MetaBakebook`, `BaseFactory`, `LocalMarkdownTrackerFactory`, `ZervFlowFactory`, managed `ci.yml` and `cd.yml`.
- Each leaf folder of the tree is a SubBakebook with its own environment; `bake foreach lint` and `bake foreach test` cover them. A stage folder can be a nested MetaBakebook.
- Root commands: e2e, state, site, dlq.
- Root commands also include `up` and `fixtures`.
- `bakelib_next/`: code meant to port to bakefile's `bakelib`, under five rules:
    1. Generic only: nothing project-specific hard-coded (no `pay`, env codes or repo names); everything comes in as parameters.
    2. Imports only `bake` and `bakelib`, never this repo's code (a convention; no lint check enforces it).
    3. Its own tests, inside the folder, so they move with it.
    4. A leaf with its own `pyproject.toml`, linked from the root by an editable path source (no uv workspace), imported as `bakelib_next`, so porting is moving the folder and changing the import.
    5. A stable module moves to bakefile as its own PR; after the release, it is deleted here and the bakefile pin bumped.
- Pinned to bakefile 0.0.105 or later, the first release with every class above.
- Plain commands in the bakebooks first. A Compose, JVM (Gradle) or Terraform Space goes to the bakefile backlog only after the same pattern has repeated here, so this project does not turn into a second one.

## Running end to end

The whole platform at once needs about 25 to 30 GB of memory, which fits neither a GitHub runner (16 GB) nor a default Docker Desktop VM. So the only run mode is staged, locally and in CI alike.

A stage is a group of services that must run at the same time because they talk to each other. It does one step of the business day, writes its outputs to shared storage, and stops. Each stage is one Compose profile, one `bake e2e --stage <name>` entry point, and one CI job.

| Stage                       | Runs                                                                                                                            | Reads                                                       | Writes                                                                          |
| --------------------------- | ------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------- | ------------------------------------------------------------------------------- |
| 0. env data (`n`, `d` only) | read-only copy of `p`'s store and Postgres, replicator or masker                                                                | `p`'s latest snapshot                                       | OLTP history, `raw.*`, the day's OLTP writes to replay in stage 1               |
| 1. streaming                | Postgres, Go service plus simulator, Kafka, Debezium, schema registry, Flink, Java market connector, Redis plus scoring service | yesterday's state and model; in `n` and `d`, stage 0's copy | `raw.oltp_*`, `fact.fraud_alert`, `mart.card_features`, DLQs, streaming metrics |
| 2. batch                    | Spark, Trino, dbt                                                                                                               | `raw`, ECB rates                                            | `stg`, `dim`, `fact`, `mart`, quarantine tables, write-audit-publish results    |
| 3. catalog                  | OpenMetadata, OpenSearch                                                                                                        | tables, dbt artifacts, lineage events                       | catalog snapshot, profiler and quality results                                  |
| 4. AI                       | model training, Feast, Ollama                                                                                                   | `fact`, `dim`, `mart`, catalog snapshot                     | new model, drift report, Text-to-SQL scores                                     |
| 5. observability and site   | Prometheus, Grafana, Astro                                                                                                      | everything above                                            | dashboards, built site                                                          |

- Core services run under every stage: the object store, Polaris and its Postgres, Airflow (from P1). Airflow orchestrates the work inside a stage; `bake` sequences the stages.
- Memory target: each stage peaks at 8 GB or less (Spark in local mode, one Flink JobManager and TaskManager, single-node Trino, Airflow `LocalExecutor`, capped heaps). A stage over the target splits. P0 measures it.
- Streaming runs as a bounded job: Flink processes the day's CDC and stops with `--drain` to a savepoint, so Iceberg commits stay exactly-once. Event-to-alert latency is real and measured, but streaming does not run beside batch. The README says so.
- Real-time scoring in stage 1 uses the model trained in stage 4 the day before, as in production.
- Day 1 has no model: stage 1 raises alerts with the Flink rules only until stage 4 has trained the first model, and the site marks those days as rules only.
- Stage 0 runs only in `n` and `d`. In `p`, stage 1 creates the day's data itself: the simulator writes the OLTP and Debezium and Flink land it in `raw`. ECB rates are pulled in stage 2.
- Order inside a stage: Compose up, `terraform apply` for `core` then the stage's own project (if any), pipelines, Compose stop.
- `bake up <stage>` starts the core plus one stage from the last state, for working on one part without the rest.

### Handoff between stages

Everything a stage writes ends up as files in a few Docker volumes:

- The object store's volume: Iceberg data and metadata files, site exports, reports, models, Terraform state.
- Polaris's Postgres volume: the catalog (which tables exist, their current snapshot).
- A `pg_dump` of the OLTP Postgres and the simulator's position (seed, calendar date).

Locally the core services stay up and the volumes stay on disk, so nothing moves. In CI a job stops the services, tars the volumes and uploads them as an Actions artifact; the next job restores them and starts on top. Services are always stopped (or dumped) before their files are copied, so the copy is consistent. Kafka, Flink checkpoints and OpenSearch are not carried: each finishes inside its own stage.

### Stages run on their own

A stage needs only its inputs, not the stage before it. Input comes from one of three places:

| Source     | What                                                                                             | Used by                                                  |
| ---------- | ------------------------------------------------------------------------------------------------ | -------------------------------------------------------- |
| Chain      | the previous stage just ran                                                                      | `bake e2e`, deploys, the daily run                       |
| Last state | `p`'s release asset or local `./.state/`                                                         | `bake up <stage> --from p`, local work on realistic data |
| Fixture    | a small boundary snapshot per stage, generated from the seed (a few business days, small volume) | PR checks, fast stage tests                              |

- Each stage boundary is a contract: a defined set of Iceberg tables and schemas, the same ones the data contracts describe.
- `bake fixtures refresh` reruns the chain on the seed and saves fresh boundary snapshots. Full e2e always runs the real chain, so a stale fixture cannot hide a break for long. Fixtures are committed while small, else attached to a `fixtures` release.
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
- State store with two backends: `local` (`./.state/`, default) and `github-release` (CI, chosen by an env var). Commands `bake state pull`, `push`, `reset`. With no state, the run rebuilds from the seed.
- Only `p` keeps state as a release asset, in one `state` release. `p` is always protected: the last 3 assets are kept, and `bake state rollback` restores an older one, so a bad run (from `main` or a `deploy-p` PR) never forces a rebuild from the seed.
- Size cap: rolling window of detailed data (e.g. 90 business days, set from P1's measurement), `fact` and `dim` aggregates kept, Iceberg snapshot expiry and compaction before saving.

### Images

- One versions file, `undercurrents/platform/images.yaml`, lists every image as `name:tag@digest` plus the Iceberg jar versions. Compose reads image names from a `bake`-generated env file, so local runs and CI pull the same digests.
- A mirror job copies each image, all architectures, to public GHCR with `crane copy`. It pulls from Docker Hub anonymously and only for digests not yet on GHCR, so a Renovate bump is a handful of pulls, well under the 100 per 6 hours. Every other job pulls from GHCR with `GITHUB_TOKEN`; a pulled upstream tag or a Docker Hub limit cannot break the daily run.
- The images total more than the 10 GB Actions cache, so each job pulls only its own stage's images, after a step that deletes the runner's preinstalled toolchains.
- Image-heavy jobs run on `ubuntu-24.04-arm`, pinned (same architecture as the Mac, 46 GB free before cleanup). `ubuntu-latest` is 26.04 with Docker 29, whose containerd image store roughly doubles image disk; moving to 26.04 needs the storage driver set. Light jobs (lint) stay on `ubuntu-latest`.
- Renovate bumps digests in batched weekly PRs (a custom regex manager for `images.yaml`) and the runner label (its `github-runners` datasource).
- Dead dependencies: Renovate's `abandonments:recommended` preset lists packages with no release for a year, and a weekly `bake` task flags archived upstream repos and opens a `.tracker/` issue. Renovate alone misses images outside Docker Hub, and a repo archived soon after its last release.

### Swappable components

Any component can die (MinIO's community edition did), so each is swappable from day one.

- Components meet through standard protocols, never product-specific features: S3, Iceberg REST, the Kafka protocol, JDBC, OTLP. A product-specific feature is allowed only behind that component's adapter, and the README lists it as migration debt.
- One setting picks the option, for example `OBJECT_STORE=rustfs|seaweedfs`: its Compose service, config fragment and adapter steps.
- One conformance test per protocol runs against every option. For S3: buckets, conditional writes (Terraform locking), STS, a Polaris write and read.
- One primary option runs the daily chain and is the only one that produces fixtures. Backups run in a weekly compat job and on PRs that touch `undercurrents/platform/`.
- Backups: the object store in P0 (SeaweedFS; if its STS fails conformance, it stays with static keys and the README says so). Each other component's backup is decided at its phase start: catalog in P1 (Lakekeeper a likely candidate), schema registry in P2 (folds in the open question below). The rest keep the protocol seam with no second option until there is a reason.

## Environments and CI

Conventions from bakefile and gcp-landing-zone (zerv shared workflows; nothing company-specific).

| Env | Data                                                                                     | Runs                                                                                           | Site  |
| --- | ---------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- | ----- |
| `d` | masked from `p` on every deploy (`--scale 0.1`), final state as a 7-day Actions artifact | PR code, small volume, no AI stage                                                             | `/d/` |
| `n` | replicated from `p` on every deploy (`--scale 1`), 7-day Actions artifact                | milestone candidate, all stages, write-audit-publish; `stg`, `dim`, `fact` compared with `p`'s | `/n/` |
| `p` | persistent release-asset snapshot, always protected; the simulator writes here           | milestone code on `main`; GitHub Environment with required approval, holds the Claude key      | root  |

- Locally `ENV` defaults to `d` (bakelib's lowest priority) with the local backend. Custom `BaseEnv` with `("d", "n", "p")` and one Env Bakebook each.
- Pages uses the `gh-pages` branch deploy mode so `/d/` and `/n/` can live beside the root.
- GitHub settings (labels, rulesets, Pages mode, the `d`/`n`/`p` environments, the approval on `p`) come from an idempotent `bake` task with `gh` and a dry run, kept in `bakelib_next/`.

### Branches and deploys

- `main` holds only milestones. `develop` branches from `main`, features branch from `develop` and squash-merge into it. At a milestone, `develop` squash-merges into `main`, is deleted, and is recreated from `main`, so the two never need syncing.
- A milestone is a phase cut line (P0 to P4), one squash commit and one release on `main`. A phase split into two specs may add a sub-milestone.
- Every branch opens a PR at once, so CI runs on it. A `deploy-d`, `deploy-n` or `deploy-p` label deploys that PR's code to the environment and holds the zerv env lock until the PR closes or loses the label. A push to `main` deploys `d`, `n` and `p`.
- `deploy-p` speeds up the early work and is removed once things settle; `deploy-d` and `deploy-n` stay.

### Secrets

- P0 needs no secrets: the mirror pulls anonymously and every other job uses `GITHUB_TOKEN`.
- Every secret the repo will need is named in one file, read as environment variables, with its purpose: an optional Docker Hub token, the Claude key (P4). That list is the seam for the bakefile backlog item "Secrets from one source: Bitwarden": when it lands, Bitwarden fills those variables, with one seed secret in GitHub.

### Environment data: replicator and masker

`p`'s data is treated as real (card numbers, names, emails in the OLTP), as in a real business. `n` sits inside the sensitive data boundary with real data; `d` sits outside it with masked data.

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

| Trigger                                    | Runs                                                                                                       |
| ------------------------------------------ | ---------------------------------------------------------------------------------------------------------- |
| PR, no label                               | `bake foreach lint`, unit tests, dbt on DuckDB, and each changed stage alone on its fixture (path filters) |
| `pre-release` label                        | zerv pre-release version, GHCR images with the pre-release tag                                             |
| `deploy-d` / `deploy-n` / `deploy-p` label | full e2e of the PR's code into that env, holding the zerv env lock until the PR closes or is unlabelled    |
| push to `main` (a milestone)               | semantic-release version, GHCR images, deploy `d`, `n`, `p`                                                |
| daily schedule                             | `p`'s next business day on `main`'s code, state snapshot, site                                             |
| manual dispatch                            | any of the above, plus the Claude baseline and stress runs (`scale`, `rate` inputs)                        |
| weekly schedule                            | compat run of backup options, dead-dependency check, image mirror catch-up                                 |

GitHub disables scheduled workflows after 60 days without repo activity; accepted, the site shows the last run date.

## Phases

Each phase ends green in CI and deployed, so the repo is a working portfolio piece if work stops after any phase. Each phase has a cut line: the minimum that counts as done. What is above the cut line and not done by then moves to the next phase or to stretch. Stretch starts only after P3.

- **P0 Foundations:** repo, bakefile setup, Compose, the object store with its backup, Polaris, Terraform `core` with state in the object store, `d`/`n`/`p`, labels and locks, Pages, state store, image mirror. No Airflow yet: `bake` runs the stub jobs.
    - PR order: one component per PR, each ending with a demo; the list is in `p0/spec.md` ("PRs") with one seed per PR in `p0/prs/`. Each PR pins only the images its own components start.
    - Spike, done on `prototype/version-matrix` (never merged): Spark wrote one Iceberg table through Polaris onto RustFS with vended credentials, and Trino read it. Flink waits for P2.
    - Stub chain: stage 2 appends one row per business day to `raw.hello` (Spark writes, Trino reads), stage 5 builds an Astro page with the row count and the last business day. `d` and `n` start from the seed on every deploy (stage 0 arrives in P1); `p` restores its state, adds the day's row and pushes the state back, and runs daily from the P0 milestone.
    - Conformance tests for S3 against RustFS and SeaweedFS, including Terraform locking and STS.
    - Measure: `bake measure <stage>` brings up each stage P0 runs (batch and site) with its real images, idle plus a smoke workload, and writes `measurements/<stage>.json` (peak memory per container, total peak, image disk, duration) to the job summary and an artifact. Over 8 GB fails the job. Each later phase measures its own stage when it builds it, with its own images.
    - `bakelib_next/` starts with the GitHub settings task and the archived-repo check.
    - Cut line: hello site deployed to `d`/`n`/`p` from a staged run with state carried between two runs.
- **P1 Batch:** Go source and simulator, ECB through Spark into Iceberg on the object store and Polaris, Trino, dbt, Airflow, dbt layers `stg`, `int`, `dim`, `fact`, `mart` with SCD2 for card and merchant, site pages from `mart`, incremental business days, stage handoff and fixtures, replicator with `--scale` (`d` gets an unmasked sample until P3). Measure snapshot size and the `n` full-refresh time. Cut line: `fact.payment` with its dimensions and one `mart` table on the site, built daily from the chain.
- **P2 Streaming:** Flink compatibility check (Flink 2.3 with Polaris and vended credentials) first, then Kafka, Debezium, schema registry, Flink SQL rules, Java card features, Java market connectors, DLQs, pipeline metrics on the site, `--rate` replay, stress run and scale page. Cut line: CDC through Flink rules into Iceberg with a DLQ; the market connector and stress run can slip.
- **P3 Quality and governance:** datacontract-cli, GX plus write-audit-publish, dbt tests, OpenMetadata, OpenTelemetry and Grafana (Terraform-provisioned), scenario calendar, determinism test, data quality page, masker for `d` with the boundary test. Cut line: write-audit-publish with quarantined days, the data quality page, and the masker.
- **P4 AI/ML:** model training, Feast, fraud model and real-time scoring, Evidently, embeddings, Text-to-SQL, MCP. Cut line: offline model scored against labels, plus Text-to-SQL eval on the site.

### History rewrite (after P4)

Revisit at the end: with only milestone squashes on `main` (see "Branches and deploys"), `main` may already be clean enough to skip this.

The repo is public from day one (free Actions and Pages). The early history will be messy, so it is rewritten once, when every stage (0 to 5) runs end to end at the P4 cut line, and before stretch starts.

- Before the rewrite, versions stay `0.x` and pre-release. Nothing should depend on a SHA or tag yet.
- Rewrite `main` into milestone commits (one per phase, P0 to P4), each keeping the dates of the last commit it replaces. Force push with branch protection lifted for that push, then restore it.
- A force push replaces only `main`. Tags, releases and GHCR images stay and must be removed explicitly:
    - each release with its tag: `gh release delete <tag> --cleanup-tag --yes` (deleting only the tag leaves the release as an untagged draft)
    - leftover tags without a release (pre-release tags): `git push origin --delete <tag>`, and locally
    - old GHCR image versions: from the package settings or `gh api`
- Versioning restarts: tag `v0.0.0` on the new first commit. semantic-release counts from there, and the next release on `main` gets its version from the milestone commits above it.
- A `bake` task does the cleanup, with a dry run that lists everything it would delete.
- Re-upload `p`'s latest state to a fresh release so the daily run continues from the same business day instead of rebuilding from the seed.
- Delete the old workflow runs. Delete merged branches.
- Accepted: closed PRs keep their original commits (GitHub keeps PR refs), and any fork keeps the old history. `main`, tags and releases are clean.
- After the rewrite, no more rewrites: squash merges only.

### Stretch

- ClickHouse for real-time OLAP
- Delta output beside Iceberg (delta-rs)
- Kubernetes with kind and Helm
- Contribute to `apache/terraform-provider-polaris` (no release yet), then move the Polaris `bake` step to it
- Market price charts, if the terms allow

## Facts to check at phase start

- Checked on 2026-12-11 for P0: arm64 images exist for every service; MinIO's community image is gone (RustFS instead); Debezium moved to `quay.io`; Docker Hub allows 100 anonymous pulls per 6 hours; an arm64 runner has 46 GB free before cleanup, x64 22 GB (53 GB after); the S3 backend works against S3-compatible stores on a best-effort basis; providers for Kafka, PostgreSQL and Grafana are maintained (Grafana 5.0 is a fresh major); Polaris has no usable Terraform provider; Iceberg 1.12.0 supports Flink 2.1 to 2.3 and Spark up to 4.1, not 4.3.
- Still open for P0: GHCR packages pushed by the mirror are public; RustFS and SeaweedFS handle `If-None-Match` for Terraform locking; SeaweedFS STS with its advanced IAM config (one Polaris blog post says it has none); RustFS's admin API for users and policies; Spark 4.1 with Polaris.
- Before P1: Polaris with Spark and Trino under load (the spike proves only the basics).
- Before P2: Flink 2.3 with Polaris and vended credentials (the Polaris guide pairs Flink 2.3 with the 2.1 runtime and static keys); Debezium 3.7 with Kafka 4.4.
- Before P2: Coinbase and Kraken market data terms; Coinbase feed reachable from a GitHub runner; Debezium `no_data` snapshot mode after a restored dump.
- Before P3: GX Core with Spark; Spark branch writes and fast-forward; Trino reads of Iceberg branches.
- Before P3: OpenLineage support for Flink, else a gap in the lineage graph.
- Before P3: dbt MetricFlow's open-source licence and Trino support; else Cube Core.
- Before P4: Feast offline store with Trino or Spark; the model-training tool's local footprint (see open questions).

## Open questions

Raised in the 2026-12-11 review (job market and feasibility), not yet decided:

- Flyte: keep as a labelled learning choice, cut (ML tasks in Airflow), or move to stretch. Its local setup runs Kubernetes inside Docker, the heaviest part of the stack, and it barely appears in job postings.
- A free cloud touchpoint: Terraform modules for one cloud, run through `validate`, `plan` and tflint in CI, never applied. Optionally a Databricks Free Edition read of the Iceberg tables.
- MLflow for experiment tracking and the model registry.
- pgvector instead of LanceDB.
- Feast and Evidently: keep in P4, or move to stretch with real-time scoring on a plain Redis lookup.
- Kubernetes (kind, two or three services) promoted from stretch to the end of P3, for platform roles.
- Smaller adds from the review: batch and streaming reconciliation test, `bake backfill <from> <to>`, an erasure scenario plus Trino access control and masked views, freshness and latency SLOs with alerts, Loki and Tempo, dbt slim CI, named supply-chain tools (Renovate, Trivy, SBOM, cosign), a cost page, a "start here" page that follows one fraud event.
- Schema registry: Confluent Schema Registry (Confluent Community License) or an Apache-licensed one (Apicurio, Karapace).

## Where this plan goes

New repo `wislertt/e2e-data-platform-in-a-box`, public from the first push, cloned at `~/vault/repos/wislertt/e2e-data-platform-in-a-box/`:

- `README.md`: pitch, architecture diagram, "why this language here".
- `docs/reference/architecture.md`: each part, its role, rejected alternatives.
- `docs/adr/`: 0001 Iceberg plus Polaris with Trino as warehouse; 0002 Airflow for the platform, Flyte for AI/ML; 0003 ephemeral CI platform with `p`-only state; 0004 staged runs only, with independent deterministic stages; 0005 `n` replicated and `d` masked from `p`, sources only, downstream rebuilt per environment; 0006 data prefixes (`raw`, `int`, `stg`, `fact`, `dim`, `mart`) on every surface, SSOT by placement, Kimball gold; 0007 swappable components behind protocol seams, one primary option produces fixtures; 0008 Astro with DuckDB-WASM and Observable Plot for the site, with its research in `docs/research/site-tool.md`.
- `GLOSSARY.md`: domain terms only (generation, producer, consumer, undercurrent, data product, business day, payment, refund, settlement, card, merchant, fraud label, fraud rule, fraud score, scenario, scenario calendar, external feed, degraded source, dead letter, quarantined day, sensitive data boundary, replicator, masker, stress run).
- This file, `.tracker/backlog/platform-plan/notes.md`, trimmed to the roadmap: phases, exit criteria, stretch list, facts to check, open questions. No separate roadmap doc.

Wiki: `00-gtd/01-action-support/e2e-data-platform-in-a-box/` with a note linking to the repo docs and a `todo.md`, plus the index entry.
