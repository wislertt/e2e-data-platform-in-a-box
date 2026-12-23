# Roadmap

The phases and their cut lines, the pull requests of P0, and the stretch list. [Architecture](architecture.md) says how each part is built.

## Phases

Each phase ends green in CI and deployed, so the repo is a working portfolio piece if work stops after any phase. Each phase has a cut line: the minimum that counts as done. What is above the cut line and not done by then moves to the next phase or to stretch. Stretch starts only after P3.

- **P0 Foundations:** planned PR by PR in [P0 pull requests](#p0-pull-requests). Cut line: the hello site deployed to `d`, `n` and `p` from a staged run with state carried between two runs.
- **P1 Batch:** Go source and simulator, ECB through Spark into Iceberg on the object store and Polaris, Trino, dbt, Airflow, dbt layers `stg`, `int`, `dim`, `fact`, `mart` with SCD2 for card and merchant, FX conversion, site pages from `mart`, incremental logical dates, stage handoff and fixtures, replicator with `--scale` (`d` gets an unmasked sample until P3). Measure snapshot size and the `n` full-refresh time. Cut line: `fact.payment` with its dimensions and one `mart` table on the site, built daily from the chain.
- **P2 Streaming:** Flink compatibility check (Flink 2.3 with Polaris and vended credentials) first, then Kafka, Debezium, schema registry, Flink SQL rules, Java card features, Java market connectors, DLQs, pipeline metrics on the site, `--rate` replay, stress run and scale page. Cut line: CDC through Flink rules into Iceberg with a DLQ; the market connector and stress run can slip.
- **P3 Quality and governance:** datacontract-cli, GX plus write-audit-publish, dbt tests, OpenMetadata, OpenTelemetry and Grafana (Terraform-provisioned), scenario calendar, determinism test, data quality page, masker for `d` with the boundary test. Cut line: write-audit-publish with quarantined days, the data quality page, and the masker.
- **P4 AI/ML:** model training, Feast, fraud model and real-time scoring, Evidently, embeddings, Text-to-SQL, MCP. Cut line: offline model scored against labels, plus Text-to-SQL eval on the site.

## P0 pull requests

Each PR adds about one component, pins only the images its own components start, and ends with a demo. Rows are in build order. A PR's number is its ID, which the docs and the code use to name it, so a PR added later takes the next free number.

| PR                           | Adds                                                                                  | Demo                                                  | Blocked by         |
| ---------------------------- | ------------------------------------------------------------------------------------- | ----------------------------------------------------- | ------------------ |
| 01 Skeleton (merged)         | bake tooling, CI, tracker, `bakelib_next`                                             | lint and tests pass in CI                             | none               |
| 02 Docs (merged)             | README, architecture, ADRs, glossary, site research                                   | the plan reads in the repo                            | 01                 |
| 03 Object store (merged)     | RustFS, the component shape, the leaf's pin file                                      | the object store's tests pass                         | 01                 |
| 16 Walking skeleton (merged) | stub stages 2 and 5, `bake e2e`, e2e in CI, Pages                                     | `deploy-d` publishes the page under `/d/`             | 03                 |
| 10 Deploy (merged)           | env bakebooks, env locks, one job per stage, handoff                                  | `deploy-d` deploys `d`; `main` deploys all three      | 16                 |
| 18 GitHub settings           | labels, merge settings and rulesets as code, through bakefile's GitHub settings Space | the live settings match the file once it is on `main` | 10                 |
| 11 State store               | `local` and `github-release` backends                                                 | `p` resumes from yesterday                            | 10                 |
| 15 Daily schedule            | daily `p` run on `main`'s code                                                        | a dispatch advances `p` and publishes the site        | 11                 |
| 12 Image upkeep              | GHCR mirror, Renovate, archived-repo check                                            | Renovate opens a bump PR, the mirror copies it        | 03                 |
| 04 Terraform core            | buckets, state in the store with locking                                              | a second `bake up` plans nothing                      | 03                 |
| 05 Catalog                   | Postgres and Polaris, catalog `pay` (static store key)                                | a table round-trips through Polaris                   | 04                 |
| 06 Scoped credentials        | store IAM and STS, Polaris credential vending                                         | a write outside the table's location is refused       | 05                 |
| 07 Batch write               | Spark replaces the stage 2 stub writer                                                | the day's row is in `raw.hello`                       | 06, 16             |
| 08 Query                     | Trino                                                                                 | Trino reads the row back                              | 07                 |
| 09 Site                      | export through Trino, DuckDB-WASM and Plot on the site                                | the site shows row count and last day, locally        | 08                 |
| 13 Backup store              | SeaweedFS adapter, compat job                                                         | the same conformance tests run on SeaweedFS           | 08                 |
| 14 Measure                   | `bake measure`, 8 GB budget                                                           | a report per P0 stage                                 | 09                 |
| 17 P0 milestone              | `develop` squash-merged to `main`, `v0.1.0`                                           | the real chain deployed to `d`, `n` and `p`           | 09, 12, 13, 14, 15 |

## Stretch

- ClickHouse for real-time OLAP
- Delta output beside Iceberg (delta-rs)
- Kubernetes with kind and Helm
- Contribute to `apache/terraform-provider-polaris` (no release yet), then move the Polaris `bake` step to it
- Market price charts, if the terms allow
