# 06: Image mirror and secrets seam

**What to build:** Every pinned image comes from GHCR, so Docker Hub limits and pulled upstream tags cannot break a run. A mirror job copies each image in the versions file, all architectures, to public GHCR, pulling from Docker Hub anonymously and only for digests not yet on GHCR. Compose reads image names from a `bake`-generated env file, so local runs and CI pull the same digests. Also the secrets seam: one list of every secret the repo will need, by name and purpose, read as environment variables.

Blocked by: 03

Status: resolved

- [ ] The mirror runs when the versions file changes and on the weekly schedule; a run with nothing new pulls nothing from Docker Hub.
- [ ] Mirrored packages are public: an anonymous pull from GHCR works.
- [x] Mirrored images keep every architecture of the source and the same digest.
- [x] Compose services use the GHCR names from the generated env file; no Compose file hard-codes an image.
- [x] The secrets list names an optional Docker Hub token (used by the mirror if set) and the future Claude key (P4); P0 runs with no secrets set.

## Comments

- Verified locally against a throwaway `registry:2` with `crane` 0.22.1: `rustfs-cli` and `polaris-admin-tool` copied with the pinned index digest, the index bytes identical to Docker Hub's, and every child manifest (linux/amd64, linux/arm64, two attestation manifests) present. A second run only checked the mirror and copied nothing. `bake -n mirror-images` lists what it would copy and copies nothing. Compose pulled and ran `${IMAGE_RUSTFS_CLI}` from the generated env file. The other five images were not copied, to spare Docker Hub pulls.
- Left unticked, only GitHub can show them: the workflow's triggers (a push or Renovate PR touching `images.yaml`, the weekly schedule), the first push to GHCR with `GITHUB_TOKEN`, and public packages with an anonymous pull. GitHub's REST API cannot change a package's visibility, so the workflow's `check-anonymous-pull` step fails until each package is set to public by hand once in its package settings.
- Anonymous GHCR answers `DENIED` for a package that was never pushed, so the mirror treats `DENIED` as missing. What GHCR answers to `GITHUB_TOKEN` for a missing package is not checked; an unexpected answer fails the run instead of pulling.
- No Compose file exists yet (ticket 05); a test fails on any Compose `image:` other than a `${IMAGE_<KEY>}` that `images.yaml` defines.
