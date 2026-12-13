# 03: `bake e2e 5-site` builds the page, and `bake e2e` runs the chain

Status: ready-for-agent

Blocked by: 02

**What to build:** Stage `5-site` end to end, from `../spec.md` ("Site (stage 5 stub)"). A new TypeScript site leaf in the consumer holds the Astro project (ADR 0008), ported and trimmed from `backup/p0-foundations` without DuckDB-WASM and Plot. Its export step uses DuckDB's Node package to read every `hello` object in the `raw` bucket over S3 and write `exp__hello.parquet` to the `exp` bucket; its build makes a page showing the row count and the last logical date, each with a stable test id, under the base path for `ENV` (`/d/`, `/n/`, `/` for `p`). The build runs in the official `node` image at the active LTS (confirm the version; expected 26), pinned as `name:tag@digest` in the leaf's own pin file and named through `IMAGE_REGISTRY`, installing with `npm ci` from the committed lockfile, with `engines` matching. `5-site` joins the root stage list after `2-batch`.

**Acceptance:**

- [ ] `bake e2e --logical-date 2026-01-01` then `--logical-date 2026-01-02` builds a page showing count 2 and last logical date 2026-01-02.
- [ ] `bake e2e 5-site --logical-date D` runs the export and build alone.
- [ ] The page is built under `/d/` for `d`; the base path per environment is tested.
- [ ] The export test puts rows in `raw` and finds one `exp__hello.parquet` with the same rows.
- [ ] The built site lands in a gitignored folder per Compose project, so two worktrees do not overwrite each other.
- [ ] No Node in mise; the Node image digest is pinned in the site leaf's pin file only.
- [ ] The leaf has lint and test commands in its own toolchain, reached by `bake foreach lint` and `bake foreach test`.
- [ ] The architecture's "Layout", "bake" and "Running end to end" describe the site leaf and the full chain as built.
- [ ] `bake lint`, `bake test` and `bake foreach test` pass.
