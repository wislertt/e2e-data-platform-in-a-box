# 16: Site on Astro with DuckDB-WASM and Observable Plot

**What to build:** Replace the classic Evidence stub in `consumer/site/` with an Astro static site that reads the `exp` export with DuckDB-WASM in the browser and charts with Observable Plot. Classic Evidence is frozen (last release 2026-02-06, no more security fixes), so the site moves before real reports land on it. The page keeps the same content: the row count and the last business day of `raw.hello`, from the `exp__hello.parquet` export. Stage 5's Compose service builds the new site in the pinned Node image, and the staged run e2e test checks the built page as before. The source for the choice is `.tracker/active/p0-foundations/research/site-tool.md`.

Blocked by: 15

Status: ready-for-agent

- [ ] Astro, `@duckdb/duckdb-wasm` and `@observablehq/plot` come from npm at exact pinned versions in a committed lockfile; DuckDB-WASM is pinned to a stable release (1.32.0 or later stable), not its npm `latest` tag, which points at a dev build.
- [ ] Telemetry is off in every build (`ASTRO_TELEMETRY_DISABLED=1`), and the Evidence packages, config and env vars are gone.
- [ ] The site builds for a base path, so the same build serves at the root, `/d/` and `/n/`; a build for `/d/` links its assets under `/d/`.
- [ ] The built page shows the row count and the last business day read from the `exp` export, and `uv run pytest tests/e2e` passes with the updated stage 5 service and test.
- [ ] The Serving row in `docs/reference/architecture.md` names Astro with DuckDB-WASM and Observable Plot, and no README, architecture or roadmap line still names Evidence as the site tool.
- [ ] A new ADR, the next number in `docs/adr/`, records the choice and the rejected options in the glossary's terms, stating the findings itself rather than linking the tracker: Evidence classic (frozen), Evidence Core (needs a server at runtime and has no DuckDB or Parquet connector), Observable Framework (stalled: one release in 20 months, community PRs unreviewed), Quarto (a generic look, a binary install, Python in the build image).
