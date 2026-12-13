# Data prefixes on every surface, SSOT by placement, Kimball gold

## Context

The same data shows up as buckets, catalog namespaces, tables, dbt folders and exported files. A reader, human or agent, should tell from a name alone what class of data it holds and whether it is a single source of truth (SSOT) or derived and rebuildable. Medallion names (bronze, silver, gold) do not say that: gold holds both SSOT facts and derived wide tables.

## Decision

Every surface uses one closed set of data prefixes instead of medallion names, and a table is SSOT when its prefix is `stg`, `fact` or `dim`, enforced by placement (Polaris grants), not by convention. Gold is Kimball: facts and dimensions, with the derived wide tables in `mart`. The prefixes, the naming convention and the rules are in [the architecture's Data prefixes section](../reference/architecture.md#data-prefixes).

The env code appears in bucket names only; catalog, namespace and topic names are the same in every environment.

Not built yet: P0 PR 04 creates the buckets and PR 05 the six namespaces and their grants. The first table, `raw.hello`, arrives in PR 07; dbt and its contracts in P1.

## Considered options

- **Medallion names on every surface.** Rejected: they do not separate SSOT from derived data.
- **An open set of prefixes.** Rejected: each new prefix needs its own policy, and reuse keeps the set readable.
- **SSOT by convention or documentation.** Rejected: a hand-made table in the right namespace would pass as SSOT.
- **The prefix repeated in the table name** (`fact.fact_payment`). Rejected: the namespace already says it.
