# Data prefixes on every surface, SSOT by placement, Kimball gold

## Context

The same data shows up as buckets, catalog namespaces, tables, dbt folders and exported files. A reader, human or agent, should tell from a name alone what class of data it holds and whether it is a single source of truth (SSOT) or derived and rebuildable. Medallion names (bronze, silver, gold) do not say that: gold holds both SSOT facts and derived wide tables.

## Decision

Every surface uses one closed set of data prefixes: `raw`, `int`, `stg`, `fact`, `dim`, `mart`, plus `log` and `exp` outside the catalog. The catalog has exactly six namespaces (`raw`, `int`, `stg`, `fact`, `dim`, `mart`). The namespace carries the prefix and the table name does not repeat it (`fact.payment`); outside the catalog the name is `<prefix>__<name>`. Medallion stays as the concept in docs and diagrams.

A table is SSOT when its prefix is `stg`, `fact` or `dim`. That is enforced by placement: only the owning pipeline's principal can write there (Polaris grants), so a hand-made table cannot become SSOT, and promotion means rebuilding a table as a dbt model through a PR, never renaming it in place. Gold is Kimball: facts with one stated grain each and dimensions with SCD2 where history matters; `mart` holds the derived wide tables. A new prefix joins only with a policy (retention, writers, readers) that no existing prefix covers.

The env code appears in bucket names only; catalog, namespace and topic names are the same in every environment.

Not built yet: P0 PR 04 creates the buckets and PR 05 the six namespaces and their grants. The first table, `raw.hello`, arrives in PR 07; dbt and its contracts in P1.

## Considered options

- **Medallion names on every surface.** Rejected: they do not separate SSOT from derived data.
- **An open set of prefixes.** Rejected: each new prefix needs its own policy, and reuse keeps the set readable.
- **SSOT by convention or documentation.** Rejected: a hand-made table in the right namespace would pass as SSOT.
- **The prefix repeated in the table name** (`fact.fact_payment`). Rejected: the namespace already says it.
