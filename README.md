# e2e-data-platform-in-a-box

An end-to-end batch and streaming data platform for payments, with fraud detection (real-time and batch) as the thread through every part. One command brings it up in local Docker. CI runs it end to end, deploys a static site, then tears it down, for $0: GitHub's free Actions, Pages, GHCR and Releases are the only cloud, and nothing runs 24/7.

Work in progress: the repo holds its tooling and docs so far. The [roadmap](docs/reference/roadmap.md) lists the phases, what each builds and the cut line that ends it.

## How it fits together

Architecture diagram: to come, once the platform skeleton exists. It will show the spin-up order: platform, generation, producer (ingestion, transformation, serving), consumer.

- **Generation**: a Go payments service on Postgres with a simulator that plants labelled fraud and follows a scenario calendar.
- **Producer**: CDC through Debezium and Kafka, ECB FX rates through Spark, Flink fraud rules and card features, dbt on Trino over Iceberg tables in Polaris and an S3 object store.
- **Consumer**: an Astro static site on GitHub Pages, the fraud model and its scoring service, a Text-to-SQL eval.
- **Undercurrents**: Airflow, data contracts and quality checks, OpenMetadata, Grafana, and the platform itself (Compose and Terraform).

The whole platform needs more memory than a free runner has, so every run is staged: each stage starts its services, does one step of the business day, writes to shared storage and stops. Streaming runs as a bounded job inside its stage, not beside batch; event-to-alert latency is still real and measured.

Environments are `d`, `n` and `p`. `p` is the public site at the root and keeps its state between daily runs; `n` (replicated from `p`) and `d` (masked from `p`) are served under `/n/` and `/d/`.

More detail: [architecture](docs/reference/architecture.md), [decisions](docs/adr/), [glossary](GLOSSARY.md).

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

## Development

```bash
bake setup-dev   # tools and the Python environment
bake lint        # every check CI runs
bake test
```

`ENV` picks the environment (`d`, `n` or `p`) and defaults to `d`.

```bash
bake up                   # the platform core: object store, Polaris and its Postgres, set up
bake down [--volumes]     # stop it; --volumes also deletes its state
bake e2e --business-day 2026-12-11 [--stage batch|site] [--catch-up]
                          # run the stages for one business day on the core, each stage's services stopped after;
                          # the site stage builds the Astro site into consumer/site/build/<compose project>/
bake state pull|push|list|rollback|reset
                          # p's state between business days; STATE_BACKEND=local (./.state/, default) or github-release
bake conformance          # the object store conformance suite on a throwaway core
uv run pytest tests/e2e   # the stages through `bake e2e` on a throwaway core
```

Until the image mirror has run, set `IMAGE_REGISTRY=` (empty) to pull each pinned image from its upstream registry. `OBJECT_STORE` picks the object store and defaults to `rustfs`.

### Migration debt

Product-specific features the platform uses, each behind its component's adapter or setup step:

- RustFS: store users and policies go through its admin API with the `rc` CLI (`undercurrents/platform/stores/rustfs/`).
- Polaris: namespaces in their own buckets need the catalog property `polaris.config.namespace-custom-location.enabled`; principals get fixed local credentials through `POST /principals/{name}/reset` (`undercurrents/platform/core/polaris.py`).

## License

[Apache-2.0](LICENSE).
