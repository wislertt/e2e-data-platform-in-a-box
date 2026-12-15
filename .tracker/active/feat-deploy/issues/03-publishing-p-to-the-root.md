# 03: Publishing `p` to the root

Status: resolved

Blocked by: 01

**What to build:** From `../spec.md` ("Publishing"). `publish-site` publishes to the active env's `site_folder` and stops refusing `p`. For `p` the Pages publisher replaces the root of `gh-pages` and keeps `d/`, `n/` and `.nojekyll`; for `d` and `n` it keeps the root. `gh-pages` stays one orphan commit, pushed with a lease and retried as today.

**Acceptance:**

- [x] Publishing to the root replaces it and keeps `d/`, `n/` and `.nojekyll`, in one orphan commit (Pages publisher tests).
- [x] Publishing to `d/` keeps the root.
- [x] `ENV=p bake publish-site --site DIR` publishes to the root; `ENV=d` to `d/` (root `publish-site` test against a bare remote).
- [x] `bake lint`, `bake test` and `bake foreach test` pass.
