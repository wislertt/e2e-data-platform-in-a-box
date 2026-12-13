# 10: Site stage

**What to build:** Stage 5: export `raw.hello` as `exp__hello.parquet` and build the Astro site (DuckDB-WASM, Observable Plot) showing the row count and the last business day. `bake e2e` runs stage 2 then stage 5; each deploy publishes its env's site to `gh-pages` (`p` at the root, `d` and `n` under `/d/` and `/n/`).

Blocked by: 09

Status: needs-triage

- [ ] Two runs for consecutive business days show row count 1, then 2, and the right last business day.
- [ ] The same build serves at the root, `/d/` and `/n/`.
- [ ] `gh-pages` is one orphan commit; each deploy replaces only its env's folder.
- [ ] In CI, each stage is one job and the state volumes travel between them as an artifact.
