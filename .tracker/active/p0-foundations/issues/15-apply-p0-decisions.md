# 15: Apply the P0 decisions

**What to build:** The decisions taken during P0 review, applied across code and docs. The repo gets an Apache-2.0 licence. The roadmap moves out of the tracker to `docs/reference/roadmap.md`, and every link follows it. Mirrored images on GHCR keep their upstream repository path instead of the `images.yaml` key, and an empty `IMAGE_REGISTRY` pulls the pinned upstream refs, replacing the special `upstream` value. A rerun of a loaded business day leaves its `raw.hello` row untouched. The architecture states the date and time convention, and the roadmap lists the time zone and fixture facts to check before P1.

Blocked by: none beyond merged tickets

Status: ready-for-agent

- [x] `LICENSE` holds the Apache-2.0 text, the same as bakefile's; `pyproject.toml` sets `license = "Apache-2.0"` and the README names the licence.
- [x] The roadmap lives at `docs/reference/roadmap.md`, and no README, spec, architecture or ADR link points at its old path.
- [x] `bake images-env` names each image `<IMAGE_REGISTRY>/<repository>:<tag>@<digest>`, `<repository>` as `images.yaml` writes it; `bake mirror-images` copies to the same path.
- [x] `IMAGE_REGISTRY=` (empty) names each image by its pinned upstream ref, and `bake mirror-images` refuses an empty registry; README and architecture document it, and no code or doc uses `IMAGE_REGISTRY=upstream`.
- [x] A rerun of a loaded business day keeps the day's `raw.hello` row and its original `_loaded_at`; the e2e test asserts it.
- [x] `architecture.md` has a "Date and time" subsection beside the metadata columns rule, and `GLOSSARY.md` defines a business day as a UTC calendar day.
- [x] The roadmap lists the time zone and fixture facts to check before P1, and `architecture.md` says fixtures are `fixtures` release assets with a committed manifest, not committed data files.
