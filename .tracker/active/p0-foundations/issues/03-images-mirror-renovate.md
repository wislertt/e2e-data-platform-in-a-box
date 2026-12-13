# 03: Pinned images, mirror and Renovate

**What to build:** The versions file from the spike (every image by tag and digest, the Iceberg jars), `bake images-env` writing the Compose env file, the mirror workflow copying each pinned image (all architectures, only missing digests) to public GHCR, and Renovate bumping digests in batched weekly PRs. Also the secrets list: every secret the repo will need, by name and purpose.

Blocked by: 01

Status: needs-triage

- [ ] `bake images-env` names each image `<IMAGE_REGISTRY>/<repository>:<tag>@<digest>`; an empty `IMAGE_REGISTRY` names the pinned upstream refs.
- [ ] The mirror runs from `ci.yml` and `cd.yml`; a run with nothing new copies nothing.
- [ ] A test checks the CI pattern: only `ci.yml`, `cd.yml`, `semantic-pull-request.yml` and `security.yml` have their own trigger, every other workflow runs from `ci.yml` or `cd.yml`, CI cancels a superseded run and CD never cancels.
- [ ] Mirrored packages are public: an anonymous pull from GHCR works.
- [ ] Renovate opens a digest bump PR for the versions file, and the mirror runs on it.
- [ ] The secrets list names an optional Docker Hub token (used by the mirror if set); P0 runs with no secrets set.
