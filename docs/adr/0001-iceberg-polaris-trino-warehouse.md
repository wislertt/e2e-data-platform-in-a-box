# Iceberg with Polaris, and Trino as the warehouse

## Context

The platform needs an open table format, a catalog every engine can share, and a SQL engine that plays the warehouse role BigQuery plays in a cloud stack. Spark, Flink, Trino, dbt and Feast all read and write the same tables, everything runs in local Docker or on a free GitHub runner, and the tools should be the ones data engineering roles ask for.

## Decision

Tables are Apache Iceberg. Apache Polaris is the catalog, reached only through the Iceberg REST protocol, with its metastore in Postgres and short-lived storage credentials vended per table location. Trino over Iceberg is the warehouse engine that dbt runs on and analysts query; DuckDB is the edge engine for the site, in-browser SQL and fast dbt unit tests.

Polaris's catalog, namespaces, principals and grants are created by an idempotent `bake` step through its REST API, not Terraform: Apache's Polaris provider has no release yet, and the one community provider is too young for the daily run.

Not built yet: P0 PR 05 brings up Polaris and its setup step, PR 06 credential vending, PRs 07 and 08 the first Spark write and Trino read. DuckDB arrives with the site in PR 09.

## Considered options

- **Delta Lake.** Rejected as the main format; a Delta output beside Iceberg is a stretch item.
- **Hudi, Paimon, DuckLake.** Rejected for Iceberg; no reason beyond the pick was recorded.
- **Lakekeeper, Nessie, Unity Catalog OSS as the catalog.** Rejected for Polaris; no reason beyond the pick was recorded. Lakekeeper stays the likely backup catalog, decided at P1 start.
- **StarRocks or Spark SQL as the warehouse.** Rejected for Trino; no reason beyond the pick was recorded.
