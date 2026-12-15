# 03: Publishing `p` to the root

Status: ready-for-agent

Blocked by: 01

**What to build:** From `../spec.md` ("Publishing"). `publish-site` publishes to the active env's `site_folder` and stops refusing `p`. For `p` the Pages publisher replaces the root of `gh-pages` and keeps `d/`, `n/` and `.nojekyll`; for `d` and `n` it keeps the root. `gh-pages` stays one orphan commit, pushed with a lease and retried as today.

**Acceptance:**

- [ ] Publishing to the root replaces it and keeps `d/`, `n/` and `.nojekyll`, in one orphan commit (Pages publisher tests).
- [ ] Publishing to `d/` keeps the root.
- [ ] `ENV=p bake publish-site --site DIR` publishes to the root; `ENV=d` to `d/` (root `publish-site` test against a bare remote).
- [ ] `bake lint`, `bake test` and `bake foreach test` pass.
