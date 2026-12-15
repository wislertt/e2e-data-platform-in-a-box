# 01: Images leaf and `bake images-env`

Status: resolved

Blocked by: None (can start immediately)

**What to build:** The images leaf from `../spec.md` ("Images" and "Layout"): its own project, linked from the root by an editable path source, holding the versions file with RustFS as its only entry, the code that reads it and renders the Compose env file, and its tests. Root `bake images-env` writes the gitignored env file, naming each image under `IMAGE_REGISTRY` or, when it is empty, by its pinned upstream ref. The root declares `lint` and `test` as foreach commands so `bake foreach lint` and `bake foreach test` reach the leaf. Root `bake test` gains the Compose guard: a check that fails on any Compose service with a hard-coded image or an `IMAGE_*` variable the versions file does not define.

**Acceptance:**

- [x] `bake images-env` writes one line per image: `<IMAGE_REGISTRY>/<repository>:<tag>@<digest>` when `IMAGE_REGISTRY` is set, the pinned upstream ref when it is empty.
- [x] The versions file holds only `images:` with RustFS; the loader accepts the missing `jars:` and `upstreams:` sections.
- [x] The env file is gitignored.
- [x] The Compose guard passes on the repo and fails on a deliberately bad Compose file (a hard-coded image, and an undefined `IMAGE_*` variable).
- [x] `bake foreach lint` and `bake foreach test` run the images leaf's lint and tests and pass.
- [x] `bake lint` and `bake test` pass.
