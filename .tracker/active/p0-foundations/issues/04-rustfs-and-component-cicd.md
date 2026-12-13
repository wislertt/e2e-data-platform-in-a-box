# 04: RustFS and the component CI/CD skeleton

**What to build:** The first platform component, RustFS, and the shape every later component follows. A leaf folder with its own `pyproject.toml`, a sub bakebook with `bake up` and `bake down`, its Compose service, and tests for the S3 contract (buckets, a refused second conditional PUT). CI runs the component's tests. The deploy to `d`, `n` and `p`: the custom env set with one Env Bakebook each, the GitHub settings task in `bakelib_next` (labels, rulesets, Pages, environments, approval on `p`), `deploy-env.yml` with the zerv env lock, and `pr-unlock.yml`. A `deploy-*` label on a PR deploys that env; a push to `main` deploys all three.

Blocked by: 03

Status: needs-triage

- [ ] The RustFS leaf has its own `pyproject.toml`, linked from the root by an editable path source.
- [ ] `bake up` twice is a no-op; `bake down [--volumes]` stops it.
- [ ] The S3 contract tests pass against RustFS locally and in CI.
- [ ] The settings task in `bakelib_next` is generic; `bake --dry-run github-settings` lists changes, a second run changes nothing.
- [ ] A PR with `deploy-d`, `deploy-n` or `deploy-p` deploys that env and holds its lock; closing or unlabelling releases it; `p` waits for approval.
- [ ] A push to `main` deploys `d`, `n` and `p` from one matrix.
- [ ] Decide whether a deploy can run in a CI run that a new push cancels, now that deploys exist.
