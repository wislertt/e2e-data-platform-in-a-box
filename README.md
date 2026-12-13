# e2e-data-platform-in-a-box

An end-to-end batch and streaming data platform for payments, with fraud detection (real-time and batch) as the thread through every part. One command will bring it up in local Docker. CI will run it end to end, deploy a static site, then tear it down, for $0: GitHub's free Actions, Pages, GHCR and Releases are the only cloud, and nothing runs 24/7.

Work in progress: the repo holds the skeleton so far (bake tooling, CI, the tracker and these docs). The platform arrives in small PRs, starting with the object store.

## How it fits together

- **Generation**: a Go payments service on Postgres with a simulator that plants labelled fraud and follows a scenario calendar.
- **Producer**: CDC through Debezium and Kafka, ECB FX rates through Spark, Flink fraud rules and card features, dbt on Trino over Iceberg tables in Polaris and an S3 object store.
- **Consumer**: an Astro static site on GitHub Pages, the fraud model and its scoring service, a Text-to-SQL eval.
- **Undercurrents**: Airflow, data contracts and quality checks, OpenMetadata, Grafana, and the platform itself (Compose and Terraform).

The whole platform needs more memory than a free runner has, so every run is staged: each stage starts its services, does one step of the day's run, writes to shared storage and stops. Each run processes one logical date, the day of data it is given as input. Streaming runs as a bounded job inside its stage, not beside batch; event-to-alert latency is still real and measured.

The environments are `d`, `n` and `p`. `p` is the public site at the root and keeps its state between daily runs; `n` (replicated from `p`) and `d` (masked from `p`) are served under `/n/` and `/d/`.

## Phases

Each phase ends green in CI and deployed. The [roadmap](.tracker/backlog/platform-plan/notes.md#phases) holds each phase's cut line.

- **P0 Foundations**: the platform skeleton, a stub run that writes one row per day and shows it on the site, deploys to `d`, `n` and `p`, and `p`'s state carried between days.
- **P1 Batch**: the Go service and simulator, ECB rates, dbt layers on Trino, Airflow.
- **P2 Streaming**: Kafka, Debezium, Flink fraud rules and card features, dead-letter queues.
- **P3 Quality and governance**: data contracts, write-audit-publish, OpenMetadata, Grafana, the masker.
- **P4 AI/ML**: the fraud model and real-time scoring, Feast, Text-to-SQL, MCP.

## Why this language here

One language per component, each where it fits best.

| Language   | Where                                                                   | Why                                                                                           |
| ---------- | ----------------------------------------------------------------------- | --------------------------------------------------------------------------------------------- |
| Go         | payments service and simulator                                          | a common language for payment APIs, built to one small static binary                          |
| Java       | Flink DataStream card features, market connectors                       | Flink's full DataStream API (keyed state, timers, side outputs) and the Kafka clients are JVM |
| Python     | Spark ingest, Airflow DAGs, ML, Feast, MCP server, env data, bake tasks | the language of Airflow, Feast and the ML tools, and of bake itself                           |
| SQL        | dbt models, Flink SQL fraud rules                                       | transforms and rules stay readable by analysts                                                |
| TypeScript | Astro site, DuckDB-WASM in-browser SQL, Observable Plot charts          | the site runs in the browser                                                                  |
| HCL        | Terraform for buckets, roles, topics, dashboards                        | Terraform's own language                                                                      |

Rejected: Scala (fading for Spark, removed from Flink 2.0's APIs) and Rust (absent from data engineering postings; Java covers the connector).

## More

- [Architecture](docs/reference/architecture.md): each part, its role and the alternatives rejected.
- [Decisions](docs/adr/): the choices that are hard to reverse, with their reasons.
- [Glossary](GLOSSARY.md): the domain terms.
- [Contributing](CONTRIBUTING.md): setup and the commands to run.

## License

[Apache-2.0](LICENSE).
