# Research: which tool builds the public static site (stage 5)

Checked 2026-12-12 against primary sources (GitHub API, npm and PyPI registries, official docs). Every date below is from the source on that day.

Written during the first pass at P0, whose stub site ran classic Evidence; that stub never reached `develop`. The decision this research led to is [ADR 0008](../adr/0008-astro-duckdb-wasm-observable-plot-site.md).

## The question

Stage 5 turns `exp` Parquet exports (`<prefix>__<name>.parquet`) into a static site on GitHub Pages: `p` at the root, `d` and `n` under `/d/` and `/n/`. It is rebuilt daily on an `ubuntu-24.04-arm` runner and in local Docker, with no server at runtime. The first pass's stub used classic Evidence `@evidence-dev/evidence` 40.1.8, built in the pinned Node image, and the plan named Evidence as the serving choice with Observable Framework as the alternative. Which tool should it be from now on, given the constraints: pinnable and Renovate-updatable, telemetry off, no account, maintained in December 2026, fits in 8 GB, looks good?

## Comparison

| Tool                                                                    | Distribution and pinning                                                                                 | License                                                                | Last release and activity                                                                             | Telemetry                                                            | Base path                                        | DuckDB / Parquet input                                       | Interactivity                                              | Build cost                                         | Migration from stub           |
| ----------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------- | ------------------------------------------------ | ------------------------------------------------------------ | ---------------------------------------------------------- | -------------------------------------------------- | ----------------------------- |
| Evidence classic (first pass)                                           | npm, pinned today [1]                                                                                    | MIT [1]                                                                | 40.1.8 on 2026-02-06; `legacy` branch last commit 2026-02-18 [1][2]                                   | `SEND_ANONYMOUS_USAGE_STATS=no` (set in the first pass)              | `deployment.basePath` [3]                        | Build-time DuckDB sources, DuckDB-WASM in browser [4]        | Inputs, dropdowns, charts                                  | SvelteKit build (not measured)                     | None                          |
| Evidence Core (new CLI)                                                 | Binary from `curl \| sh`, or versioned Vercel blob URL with sha256; not on npm or GitHub releases [5][6] | MIT [7]                                                                | CLI 0.13.1, commits daily [8]                                                                         | Opt-out via `EVIDENCE_TELEMETRY_DISABLED` or `DO_NOT_TRACK` [9]      | n/a                                              | No DuckDB or file connector; server-side queries [10][11]    | Rich, but server rendered                                  | n/a                                                | Rewrite (Markdoc syntax) [11] |
| Observable Framework                                                    | npm `@observablehq/framework` [12]                                                                       | ISC [12]                                                               | 1.13.4 on 2026-03-02, previous 2025-04-16; last commit 2026-05-15; open PRs unmerged since March [13] | Opt-out via `OBSERVABLE_TELEMETRY_DISABLE` [14]                      | Relative links; `base` only affects 404 [15][16] | Parquet via front-matter `sql:`, DuckDB-WASM in browser [17] | Inputs, Plot, any JS                                       | esbuild + rollup (light, not measured)             | Small to medium               |
| Quarto dashboards                                                       | GitHub release tarball incl. `linux-arm64`, or PyPI `quarto-cli` sdist that downloads it [18][19]        | MIT [19]                                                               | Stable 1.11.9 (2026-11-02), 1.12.3 pre-release 2026-11-17 [18][19]                                    | Not found in docs (unverified)                                       | Relative links in websites (unverified)          | Python or R cells at build; OJS in browser [20]              | Value boxes, cards, sidebars, OJS inputs [20]              | Pandoc + Deno binary, plus Jupyter if Python cells | Medium                        |
| Astro or Vite + DuckDB-WASM + Mosaic vgplot / Observable Plot / ECharts | npm, all pinnable [21]                                                                                   | MIT (Astro), BSD-3 (Mosaic), ISC (Plot), Apache-2.0 (ECharts) [21][22] | Astro 7.5.1 2026-12-11; vgplot 0.35.1 2026-11-16; Plot 0.6.19; ECharts 6.1.0 [21]                     | Astro opt-out via `ASTRO_TELEMETRY_DISABLED=1` [23]; Vite none known | `base` option [24]                               | Any: DuckDB at build, DuckDB-WASM in browser [22]            | Whatever you build; Mosaic gives linked cross-filters [22] | Light                                              | Largest: components are yours |
| Marimo WASM export                                                      | PyPI `marimo` [25]                                                                                       | Apache-2.0 [25]                                                        | 0.26.1 on 2026-12-03 [25]                                                                             | Not verified                                                         | Not documented [26]                              | Python, DuckDB, Polars in Pyodide [26]                       | Full notebook UI                                           | Light build, heavy page load                       | Rewrite                       |
| Shinylive / stlite                                                      | PyPI `shinylive`, npm `@stlite/*` [25][21]                                                               | MIT / Apache-2.0 [27]                                                  | Shinylive 0.11.1 2026-12-11; stlite 1.14.0 2026-12-09 [27]                                            | Not verified                                                         | Not documented                                   | Python in Pyodide                                            | Full app                                                   | About 13 MB Pyodide base, pandas +13 MB [28]       | Rewrite                       |
| SQLRooms                                                                | npm `@sqlrooms/*` [21]                                                                                   | MIT [27]                                                               | 0.29.0, nightlies through 2026-12-09 [21]                                                             | Not verified                                                         | Vite app                                         | DuckDB-WASM native                                           | Rich React app                                             | Light                                              | Rewrite, React app            |

Excluded because they need a server at runtime: Superset, Metabase, Streamlit server, Dash, Rill (`rill start` runs a local server, publishing is `rill deploy` to Rill Cloud [29]), and self-hosted Evidence Core (`evidence serve`, see below). MkDocs Material is out: it has no dashboard components, and it is in maintenance mode, with critical fixes only "through May 5, 2027", while its team builds Zensical [30].

## Evidence classic (first pass)

Frozen. The last npm release is 2026-02-06 and the `legacy` branch stopped on 2026-02-18 [1][2]. When an issue reported npm audit vulnerabilities from pinned transitive dependencies, the team closed it on 2026-08-25 with a pointer to the new Evidence Core [31]. It still works and has every feature stage 5 needs (base path [3], DuckDB at build time, in-browser SQL [4]), but it gets no more security fixes, and no community fork was found. It is fine as the P0 stub. It is a poor base for the next two years.

## Evidence Core (new CLI): dealbreaker

- **Not a static site generator.** Evidence's own migration guide says: "Legacy Evidence is a static website generator ... Evidence Studio has a live connection to a database", with "No build, Queries re-run on page load" [11]. Self-hosting means the `evidence serve` Docker image, a "production server" with HTTP Basic Auth [10]. The CLI has no build or export command [32].
- **No DuckDB or Parquet input.** The direct connectors are Athena, BigQuery, ClickHouse, Cube, Databricks, Fabric, MotherDuck, Postgres, Redshift, Snowflake and SQL Server [33]. SQL runs "server-side: ClickHouse, or your warehouse's dialect" [11].
- **Distribution.** `install.sh` reads `version.json` from a Vercel blob store and downloads a binary checked by sha256 [5][6]. Versioned URLs (`.../cli/v0.13.1/evidence-linux-arm64`) would let you pin with a checksum, but neither npm nor GitHub releases has them, so Renovate would need a custom datasource. The `evidencedev/serve` image could be pinned by digest [10], but it is a server.
- Studio coupling: SQL models, the warehouse and access control exist only in Studio [10].

Evidence Core fails the "no server at runtime" and "DuckDB/Parquet input" constraints outright.

## Observable Framework

The closest fit by design: a static site generator for dashboards, Markdown plus JS, data loaders in any language, Parquet registered with `sql:` front matter and queried by DuckDB-WASM in the browser [17]. It ships a GitHub Pages guide [16], generates relative links (`relativePath` in `src/path.ts` [15]), and lets you turn telemetry off [14]. The license is ISC, the package is on npm [12], and its theming looks portfolio-quality.

The risk is maintenance. There has been one release in 20 months (1.13.3 on 2025-04-16, 1.13.4 on 2026-03-02). The last commit is 2026-05-15. Community PRs from March to December 2026 sit unreviewed [13]. The bundled DuckDB-WASM is pinned at 1.29.0 / DuckDB 1.1.1 (`src/duckdb.ts`) [34], so you would override it with a newer `npm:@duckdb/duckdb-wasm` import. No end-of-life notice was found, but on activity it is close to where Evidence classic was before it froze.

## Quarto dashboards

Static dashboards are first class: "Dashboards can be deployed as static web pages (no special server required)", with value boxes, cards, sidebars and toolbars, and Python, R, Julia or Observable JS cells [20]. Stage 5 could read the Parquet with DuckDB in a Python cell at build time, and add OJS cells (which run in the browser) for filters. Releases are frequent: GitHub has an official `linux-arm64` tarball, and Renovate can track it through the `github-releases` datasource plus a checksum [18]. PyPI `quarto-cli` is an sdist that downloads the binary from GitHub during install, so the digest you pin covers only the wrapper [19]. Costs: pages are Pandoc documents rather than components, the Bootstrap look is clean but generic, and a Python engine needs Jupyter in the build image. Telemetry and subpath behaviour were not verified from the docs.

## Astro (or plain Vite) with DuckDB-WASM and Mosaic vgplot or Observable Plot

The highest-ceiling option, built from very active parts: Astro 7.5.1 released the day before this check, Mosaic 0.35.1 on 2026-11-16, DuckDB-WASM commits on 2026-12-07 [21][22][35]. Static output is the default, and `base` handles `/d/` and `/n/` [24]. Telemetry turns off with one env var [23]. Mosaic queries DuckDB-WASM in the browser and cross-filters linked views [22], which covers both "in-browser SQL" and "simple filters". Pages are `.astro` or MDX files reviewed in PRs. Build time and memory are small.

Costs: you own the KPI, chart and table components that Evidence gave you for free, so expect a few days for a small component kit. DuckDB-WASM's npm `latest` tag points at a dev build (`1.33.1-dev57.0`), and the last stable npm version is 1.32.0 from 2025-12-16 [35]. Pin the exact version and check how Renovate treats that dist-tag.

## Marimo, Shinylive, stlite, SQLRooms

All are active, but they solve a different problem. Marimo WASM and Shinylive/stlite run Python in Pyodide: the page needs internet access to fetch Pyodide and packages from a CDN [26], with roughly 13 MB of base download before pandas [28]. That is heavy for a public dashboard landing page and adds a third-party runtime dependency. SQLRooms is a toolkit for React DuckDB-WASM apps [27], which only makes sense if the site becomes an analysis app rather than a set of report pages. Marimo could still host one "explore the data" page later.

## Recommendation

Replace Evidence before the real reports land in later phases. (The first pass would have kept its 40.1.8 stub through P0; the replanned P0 builds its stub site on Astro per ADR 0008, in PR 09.)

1. **Astro + DuckDB-WASM + Mosaic vgplot (Observable Plot as fallback for charts).** Every part is active, on npm, permissively licensed, base-path aware and telemetry-free (Astro's can be disabled). It meets every constraint, including in-browser SQL and pages as code, and gives the strongest portfolio look. Its cost is the one-off component kit. It also fits ADR 0007: the site reads Parquet over plain files, so swapping chart libraries does not touch the platform.
2. **Quarto dashboards.** The lowest-effort static dashboard tool that is clearly alive: official arm64 binaries, frequent releases, dashboard components built in, Python and DuckDB at build time, and OJS for filters. Pick it if speed of authoring matters more than look and in-browser SQL.

Observable Framework is technically the best match, but it is not first because its activity has stalled (one release in 20 months, unreviewed PRs). If its activity resumes, it becomes the easiest migration. Update the architecture's Serving row: Evidence Core cannot be the upgrade path.

## Open questions

- Does Renovate's npm datasource propose `@duckdb/duckdb-wasm` dev builds while `latest` points at one? Test this in the Renovate config, or pin by the GitHub release instead.
- Measure the build time and peak memory of Astro and Quarto on `ubuntu-24.04-arm` with a 10 page prototype. Nothing here is measured.
- Quarto: confirm there is no telemetry and that links stay relative under `/d/`; confirm `quarto-cli` arm64 install from PyPI.
- Is the decision worth an ADR? Answered: yes, ADR 0008, with Observable Plot for the charts.
- Check Observable Framework activity again at the start of the phase that builds the real reports.

## Sources

1. npm registry, `npm view @evidence-dev/evidence version license time` (40.1.8, MIT, 2026-02-06); https://www.npmjs.com/package/@evidence-dev/evidence
2. `legacy` branch commits: https://github.com/evidence-dev/evidence/commits/legacy
3. Base path e2e config and docs (legacy): https://github.com/evidence-dev/evidence/blob/legacy/e2e/base-path/evidence.config.yaml, https://github.com/evidence-dev/evidence/tree/legacy-docs/sites/docs/pages/deployment/configuration/base-paths
4. Migration guide table, "SQL: DuckDB, in-browser (WASM)" for legacy: https://github.com/evidence-dev/evidence/blob/main/docs/migration-guide.mdx
5. Installer script: https://evidence.studio/install.sh
6. Version manifest (0.13.1, per-platform URLs and sha256): https://gaamozau3jchzs3r.public.blob.vercel-storage.com/cli/version.json
7. README, install and license: https://github.com/evidence-dev/evidence/blob/main/README.md
8. Commits, "chore(cli): release 0.13.1" 2026-12-11: https://github.com/evidence-dev/evidence/commits/main
9. CLI telemetry: https://github.com/evidence-dev/evidence/blob/main/docs/cli/index.mdx
10. Self Host (Docker `evidence serve`, Basic Auth, feature table): https://github.com/evidence-dev/evidence/blob/main/docs/self-host/index.mdx
11. Migration guide: https://github.com/evidence-dev/evidence/blob/main/docs/migration-guide.mdx
12. npm `@observablehq/framework` (1.13.4, ISC): https://www.npmjs.com/package/@observablehq/framework
13. Releases, commits and open PRs: https://github.com/observablehq/framework/releases, https://github.com/observablehq/framework/commits/main, https://github.com/observablehq/framework/pulls
14. Telemetry env var: https://github.com/observablehq/framework/blob/main/src/telemetry.ts
15. Relative link resolution: https://github.com/observablehq/framework/blob/main/src/path.ts
16. Config `base` and deploying: https://observablehq.com/framework/config#base, https://observablehq.com/framework/deploying
17. SQL and Parquet: https://observablehq.com/framework/sql
18. Quarto releases and assets: https://github.com/quarto-dev/quarto-cli/releases
19. PyPI `quarto-cli` (1.11.9, MIT, sdist downloads binaries): https://pypi.org/project/quarto-cli/
20. Quarto dashboards: https://quarto.org/docs/dashboards/
21. npm registry metadata for `astro`, `@uwdata/vgplot`, `@observablehq/plot`, `echarts`, `@sqlrooms/duckdb`, `@stlite/browser`: https://www.npmjs.com/package/astro, https://www.npmjs.com/package/@uwdata/vgplot
22. Mosaic README and license: https://github.com/uwdata/mosaic
23. Astro telemetry: https://astro.build/telemetry/
24. Astro `base` and `output`: https://docs.astro.build/en/reference/configuration-reference/
25. PyPI JSON API: https://pypi.org/pypi/marimo/json, https://pypi.org/pypi/shinylive/json
26. Marimo WebAssembly HTML export: https://docs.marimo.io/guides/exporting/webassembly_html/
27. GitHub repos: https://github.com/posit-dev/shinylive, https://github.com/whitphx/stlite, https://github.com/sqlrooms/sqlrooms
28. Shinylive for Python: https://shiny.posit.co/py/get-started/shinylive.html
29. Rill README: https://github.com/rilldata/rill
30. Zensical announcement: https://squidfunk.github.io/mkdocs-material/blog/2025/11/05/zensical/
31. Issue on vulnerabilities, closed 2026-08-25: https://github.com/evidence-dev/evidence/issues/3302
32. CLI commands: https://github.com/evidence-dev/evidence/blob/main/docs/cli/commands.mdx
33. Direct connectors: https://github.com/evidence-dev/evidence/tree/main/docs/direct-connectors
34. Framework DuckDB pin: https://github.com/observablehq/framework/blob/main/src/duckdb.ts
35. npm `@duckdb/duckdb-wasm` dist-tags and versions, repo commits: https://www.npmjs.com/package/@duckdb/duckdb-wasm, https://github.com/duckdb/duckdb-wasm/commits/main
