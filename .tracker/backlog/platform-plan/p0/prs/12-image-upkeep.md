# 12: Image upkeep

Status: needs-triage

Blocked by: 03

**Goal:** Pinned images stay current and reachable without Docker Hub.

**Demo:** The mirror copies every pinned image to public GHCR; Renovate opens a digest bump PR and the mirror runs on it.

**Includes:**

- The mirror workflow: collects the pins from every component leaf's pin file, then `crane copy` of each pinned image, all architectures, to public GHCR, only for missing digests, pulling anonymously.
- Every other job pulls from GHCR with `GITHUB_TOKEN`.
- Renovate: the config (`.github/renovate.json5`, digests in batched weekly PRs over every leaf's pin file, the runner label, `abandonments:recommended`) landed in PR 03; this PR checks it opens a bump PR once the Renovate app runs on the repo.
- A weekly archived-repo check in `bakelib_next` that opens a `.tracker/` issue per archived upstream repo.

**Acceptance:**

- [ ] The mirror runs from `ci.yml` and `cd.yml`; a run with nothing new copies nothing.
- [ ] Mirrored packages are public: an anonymous pull from GHCR works.
- [ ] Renovate opens a digest bump PR for a leaf's pin file, and the mirror runs on it.
- [ ] The Dependency Dashboard lists abandoned packages.
- [ ] The archived-repo check is generic, tested against a fake `gh`, and opens one issue per finding without duplicates on reruns.

**To grill:**

- Renovate reads its config from the default branch, and `.github/renovate.json5` is on `develop`, not yet on `main`. The bump PR in the acceptance list needs it there, while the P0 milestone (PR 17) waits for this PR.
- Order: listed after the state store, but only blocked by PR 03; it moves earlier if Docker Hub limits bite.
- Fact to check: GHCR packages pushed by the mirror can be made public from the workflow.
- Port from `backup/p0-foundations`: `.github/workflows/mirror-images.yml`.
