# e2e-data-platform-in-a-box: roadmap

Status: needs-triage

The one roadmap: phases and their cut lines, the history rewrite, stretch, the facts to check at each phase start, and the questions still open. Agreed in grilling sessions on 2026-12-11 and 2026-12-13.

How the platform is built lives in the repo's own docs: [README](../../../README.md), [architecture](../../../docs/reference/architecture.md), [ADRs](../../../docs/adr/) and [glossary](../../../GLOSSARY.md). Each phase becomes a spec in `.tracker/active/` when it starts.

## Phases

Each phase ends green in CI and deployed, so the repo is a working portfolio piece if work stops after any phase. Each phase has a cut line: the minimum that counts as done. What is above the cut line and not done by then moves to the next phase or to stretch. Stretch starts only after P3.

- **P0 Foundations:** planned PR by PR in [p0/spec.md](p0/spec.md), one seed per PR in `p0/prs/`. Cut line: the hello site deployed to `d`, `n` and `p` from a staged run with state carried between two runs.
- **P1 Batch:** Go source and simulator, ECB through Spark into Iceberg on the object store and Polaris, Trino, dbt, Airflow, dbt layers `stg`, `int`, `dim`, `fact`, `mart` with SCD2 for card and merchant, FX conversion, site pages from `mart`, incremental logical dates, stage handoff and fixtures, replicator with `--scale` (`d` gets an unmasked sample until P3). Measure snapshot size and the `n` full-refresh time. Cut line: `fact.payment` with its dimensions and one `mart` table on the site, built daily from the chain.
- **P2 Streaming:** Flink compatibility check (Flink 2.3 with Polaris and vended credentials) first, then Kafka, Debezium, schema registry, Flink SQL rules, Java card features, Java market connectors, DLQs, pipeline metrics on the site, `--rate` replay, stress run and scale page. Cut line: CDC through Flink rules into Iceberg with a DLQ; the market connector and stress run can slip.
- **P3 Quality and governance:** datacontract-cli, GX plus write-audit-publish, dbt tests, OpenMetadata, OpenTelemetry and Grafana (Terraform-provisioned), scenario calendar, determinism test, data quality page, masker for `d` with the boundary test. Cut line: write-audit-publish with quarantined days, the data quality page, and the masker.
- **P4 AI/ML:** model training, Feast, fraud model and real-time scoring, Evidently, embeddings, Text-to-SQL, MCP. Cut line: offline model scored against labels, plus Text-to-SQL eval on the site.

## History rewrite (after P4)

Revisit at the end: with only milestone squashes on `main`, `main` may already be clean enough to skip this.

The repo is public from day one (free Actions and Pages). The early history will be messy, so it is rewritten once, when every stage (0 to 5) runs end to end at the P4 cut line, and before stretch starts.

- Before the rewrite, versions stay `0.x` and pre-release. Nothing should depend on a SHA or tag yet.
- Rewrite `main` into milestone commits (one per phase, P0 to P4), each keeping the dates of the last commit it replaces. Force push with branch protection lifted for that push, then restore it.
- A force push replaces only `main`. Tags, releases and GHCR images stay and must be removed explicitly:
    - each release with its tag: `gh release delete <tag> --cleanup-tag --yes` (deleting only the tag leaves the release as an untagged draft)
    - leftover tags without a release (pre-release tags): `git push origin --delete <tag>`, and locally
    - old GHCR image versions: from the package settings or `gh api`
- Versioning restarts: tag `v0.0.0` on the new first commit. semantic-release counts from there, and the next release on `main` gets its version from the milestone commits above it.
- A `bake` task does the cleanup, with a dry run that lists everything it would delete.
- Re-upload `p`'s latest state to a fresh release so the daily run continues from the same logical date instead of rebuilding from the seed.
- Delete the old workflow runs. Delete merged branches.
- Accepted: closed PRs keep their original commits (GitHub keeps PR refs), and any fork keeps the old history. `main`, tags and releases are clean.
- After the rewrite, no more rewrites: squash merges only.

## Stretch

- ClickHouse for real-time OLAP
- Delta output beside Iceberg (delta-rs)
- Kubernetes with kind and Helm
- Contribute to `apache/terraform-provider-polaris` (no release yet), then move the Polaris `bake` step to it
- Market price charts, if the terms allow

## Facts to check at phase start

- Checked on 2026-12-11 for P0: arm64 images exist for every service; MinIO's community image is gone (RustFS instead); Debezium moved to `quay.io`; Docker Hub allows 100 anonymous pulls per 6 hours; an arm64 runner has 46 GB free before cleanup, x64 22 GB (53 GB after); the S3 backend works against S3-compatible stores on a best-effort basis; providers for Kafka, PostgreSQL and Grafana are maintained (Grafana 5.0 is a fresh major); Polaris has no usable Terraform provider; Iceberg 1.12.0 supports Flink 2.1 to 2.3 and Spark up to 4.1, not 4.3.
- Still open for P0, with what the first pass on `backup/p0-foundations` found. Treat each as expected, not proven:
    - RustFS refuses a second conditional PUT, so Terraform locking works: first pass found yes (its conformance suite passed against RustFS); reconfirm in PR 03 (the conditional PUT) and PR 04 (two Terraform operations blocking each other).
    - Polaris on a fresh Postgres: first pass found its bootstrap fails until the `polaris_schema` schema exists, which Polaris 1.9.1 does not create; reconfirm in PR 05.
    - RustFS's admin API for users and policies: first pass found it works through the `rustfs/rc` CLI (`rc admin user add`, `rc admin policy create`, `rc admin policy attach`), with idempotent reruns not tested; reconfirm in PR 06.
    - RustFS STS with Polaris: first pass found `AssumeRole` works for a non-root store user with `sts:AssumeRole`, and RustFS enforces the session policy Polaris attaches; reconfirm in PR 06.
    - Spark 4.1 with Polaris: first pass found it works through the Iceberg REST catalog with `iceberg-spark-runtime-4.1_2.13:1.12.0`, and Spark 3.5 was not needed; reconfirm in PR 07.
    - Trino 484 on the store: first pass found its S3 file system switch is `fs.s3.enabled`, not `fs.native-s3.enabled`; reconfirm in PR 08.
    - GHCR packages pushed by the mirror are public: first pass found GitHub's REST API cannot change a package's visibility, so each package was set public by hand once after its first mirror run; reconfirm in PR 12.
    - SeaweedFS STS with its advanced IAM config (one Polaris blog post says it has none): first pass found it works, but only with a named role in that config, because SeaweedFS scopes an `AssumeRole` with no role ARN to a role named after the caller; SeaweedFS 4.57 passed every conformance item; reconfirm in PR 13.
- Before P1: Polaris with Spark and Trino under load (the spike proves only the basics).
- Before P1: the Airflow mapping. A DAG run triggered at 00:00 on 14 December must process logical date 13 December: the DAG uses a daily-interval timetable (`CronDataIntervalTimetable`, or `CronTriggerTimetable(..., interval=timedelta(days=1))`) and passes the date of its `data_interval_start`. A bare `@daily` or cron string gives a zero-width interval, so both `data_interval_start` and `logical_date` would be 14 December.
- Before P1, time zones: ECB rates are dated in Frankfurt time and published about 16:00 CET, so check that the daily run starts after the day's rate is out. Late data lands by its UTC `created_at`. The scaler's time jitter stays within the UTC day. Time-of-day fraud features use local time, so merchants and customers need `tz`. Test SCD2 at the day boundary. Build `dim.date` on UTC days.
- Before P2: Flink 2.3 with Polaris and vended credentials (the Polaris guide pairs Flink 2.3 with the 2.1 runtime and static keys); Debezium 3.7 with Kafka 4.4.
- Before P2: Coinbase and Kraken market data terms; Coinbase feed reachable from a GitHub runner; Debezium `no_data` snapshot mode after a restored dump.
- Before P3: GX Core with Spark; Spark branch writes and fast-forward; Trino reads of Iceberg branches.
- Before P3: OpenLineage support for Flink, else a gap in the lineage graph.
- Before P3: dbt MetricFlow's open-source licence and Trino support; else Cube Core.
- Before P4: Feast offline store with Trino or Spark; the model-training tool's local footprint (see "Open questions").

## Open questions

Raised in the 2026-12-11 review (job market and feasibility), not yet decided:

- Flyte: keep as a labelled learning choice, cut (ML tasks in Airflow), or move to stretch. Its local setup runs Kubernetes inside Docker, the heaviest part of the stack, and it barely appears in job postings.
- A free cloud touchpoint: Terraform modules for one cloud, run through `validate`, `plan` and tflint in CI, never applied. Optionally a Databricks Free Edition read of the Iceberg tables.
- MLflow for experiment tracking and the model registry.
- pgvector instead of LanceDB.
- Feast and Evidently: keep in P4, or move to stretch with real-time scoring on a plain Redis lookup.
- Kubernetes (kind, two or three services) promoted from stretch to the end of P3, for platform roles.
- Batch and streaming reconciliation. Flink is the fast lane and dbt the slow one over the same payments, but dbt reads `raw.oltp_*`, which Flink wrote, so a dropped or duplicated CDC event reaches `fact.payment` unchecked. Three checks, by phase:
    - Source to raw (P2, or P3 with GX): per logical date, the OLTP Postgres row count and amount total against `raw.oltp_payments`. Proves "no double counting" for late data.
    - Stream against batch features (P4, with Feast): Flink's `mart.card_features` against dbt's recompute for the same day, to catch skew between serving and training.
    - Authorisation against settlement (scope decision): the simulator also writes a daily acquirer settlement file, landed in batch and reconciled against the day's authorisations, the classic slow lane in payments. Adds a source, so decide before P1 plans `fact.settlement`.
- Smaller adds from the review: `bake backfill <from> <to>`, an erasure scenario plus Trino access control and masked views, freshness and latency SLOs with alerts, Loki and Tempo, dbt slim CI, named supply-chain tools (Renovate, Trivy, SBOM, cosign), a cost page, a "start here" page that follows one fraud event.
- Schema registry: Confluent Schema Registry (Confluent Community License) or an Apache-licensed one (Apicurio, Karapace). Folds into the P2 backup decision.
