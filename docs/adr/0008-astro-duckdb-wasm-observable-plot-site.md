# Astro with DuckDB-WASM and Observable Plot for the public site

## Context

The public site is the consumer that shows every environment's state: `p` at the root, `d` and `n` under `/d/` and `/n/` on GitHub Pages. Stage 5 rebuilds it for each logical date from `exp` Parquet exports, in local Docker and on a free GitHub runner, with no server at runtime. The tool must come pinned from a package registry that Renovate tracks, run with telemetry off and no account, build within the 8 GB stage budget, accept a base path, and still be maintained. The plan first picked classic Evidence, which froze in February 2026, before any real report reached the site.

## Decision

The site is an Astro static site. DuckDB-WASM reads the `exp` exports twice: in Node at build time, so the built HTML already holds the numbers, and in the browser for in-browser SQL. Observable Plot draws the charts. Astro, `@duckdb/duckdb-wasm` and `@observablehq/plot` come from npm at exact versions in a committed lockfile. DuckDB-WASM stays on a stable release, because its npm `latest` tag points at a dev build. Every build sets `ASTRO_TELEMETRY_DISABLED=1`, and stage 5 passes the environment's base path, so one source tree serves at the root, `/d/` and `/n/`. The site owns its components: the KPI, chart and table pieces a dashboard tool would ship are written here.

The evidence behind this choice, checked on 2026-12-12, is in the [site tool research](../research/site-tool.md).

Not built yet: P0 PR 09 builds the stub site.

## Considered options

- **Evidence classic.** Rejected: frozen. Its last npm release was 40.1.8 on 2026-02-06, its `legacy` branch stopped on 2026-02-18, and its team closed a report of vulnerable pinned dependencies by pointing at Evidence Core, so it gets no more security fixes.
- **Evidence Core, the new Evidence CLI.** Rejected: it is not a static site generator. Its pages re-run queries on a server at page load (`evidence serve`), it has no DuckDB or Parquet connector, and it ships as a binary outside npm and GitHub releases.
- **Observable Framework.** Rejected for now: stalled. It made one release in 20 months (1.13.3 in April 2025, 1.13.4 in March 2026), and community PRs sit unreviewed. By design it is the closest fit, so it is the alternative if its activity resumes.
- **Quarto dashboards.** Rejected: pages look generic, the tool installs as a Pandoc and Deno binary rather than an npm package, and querying the exports at build time puts Python and Jupyter in the build image.
