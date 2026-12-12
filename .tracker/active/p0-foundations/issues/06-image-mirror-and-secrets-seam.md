# 06: Image mirror and secrets seam

**What to build:** Every pinned image comes from GHCR, so Docker Hub limits and pulled upstream tags cannot break a run. A mirror job copies each image in the versions file, all architectures, to public GHCR, pulling from Docker Hub anonymously and only for digests not yet on GHCR. Compose reads image names from a `bake`-generated env file, so local runs and CI pull the same digests. Also the secrets seam: one list of every secret the repo will need, by name and purpose, read as environment variables.

Blocked by: 03

Status: ready-for-agent

- [ ] The mirror runs when the versions file changes and on the weekly schedule; a run with nothing new pulls nothing from Docker Hub.
- [ ] Mirrored packages are public: an anonymous pull from GHCR works.
- [ ] Mirrored images keep every architecture of the source and the same digest.
- [ ] Compose services use the GHCR names from the generated env file; no Compose file hard-codes an image.
- [ ] The secrets list names an optional Docker Hub token (used by the mirror if set) and the future Claude key (P4); P0 runs with no secrets set.
