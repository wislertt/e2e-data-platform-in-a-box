# 06: Each component leaf pins its own images

Status: resolved

Blocked by: 01, 02

**What to build:** Remove the `undercurrents/platform/images` leaf, so each component leaf pins its own images ("Layout" and "Images" in `../spec.md`). Each leaf folder stands for one real repo (`docs/reference/architecture.md` › Layout), and a repo whose only job is to hold other repos' pins does not match real practice. Today the object store is the only component, so its pin file and the pin code (parse and load, `render_env`, `write_env`, the Compose guard) move into `undercurrents/platform/object-store`, with their tests. The leaf's `up` writes the leaf's own gitignored env file. Root `bake images-env` and the `images-env` step of root `up` go, and so does root `tests/test_images.py`; the leaf's tests run the guard over the leaf's own folder instead. The pin code stays inline in the leaf, following "Layout" in `../spec.md`: nothing of the component shape is extracted until Postgres and Polaris repeat it.

**Acceptance:**

- [x] `undercurrents/platform/images` is gone, with its root dependency, uv sources, `sub_bakebooks` entry and lockfile entries.
- [x] The object store's pin file holds only RustFS, and the leaf's `up` writes `IMAGE_<KEY>=<ref>` lines to a gitignored env file in the leaf, under `IMAGE_REGISTRY` or, when it is empty, by the pinned upstream ref.
- [x] The leaf's tests run the Compose guard over the leaf's own folder against its own pin file, and once against a deliberately bad Compose file.
- [x] `bake up --plan` lists only `object-store`, and `bake --help` has no `images-env`.
- [x] The architecture doc and PR 12's seed describe one pin file per component leaf, with the mirror collecting pins from every leaf.
- [x] `bake lint --all-tiers`, `bake test`, `bake foreach lint` and `bake foreach test` pass.

## Comments

- 2026-12-13: Tradeoff: until the pin code is extracted, each leaf guards only its own folder, so no repo-wide guard covers a Compose file outside a leaf that has the code. Extracting the pin code to shared code, with a repo-wide guard, is due when the second component (PR 05) arrives.
