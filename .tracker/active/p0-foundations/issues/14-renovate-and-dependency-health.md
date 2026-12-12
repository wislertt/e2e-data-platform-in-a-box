# 14: Renovate and dependency health

**What to build:** Dependencies that stay current and warn before they die. Renovate bumps image digests in the versions file in batched weekly PRs (custom regex manager), bumps the pinned runner label (its `github-runners` datasource) and has the `abandonments:recommended` preset on. A weekly archived-repo check in `bakelib_next` looks up the upstream repo behind each pinned dependency and opens a `.tracker/` issue for any that is archived.

Blocked by: 04, 06

Status: resolved

- [ ] Renovate opens a digest bump PR for the versions file, and the mirror runs on it.
- [x] Renovate recognises the `ubuntu-24.04-arm` label.
- [ ] The Dependency Dashboard lists abandoned packages.
- [x] The archived-repo check is generic (repos passed in), tested against a fake `gh`, and opens one `.tracker/` issue per finding without duplicates on re-runs.
- [ ] The check runs on the weekly schedule.

## Comments

- Renovate 45.30.2 checked offline: `renovate-config-validator --strict` passes on `.github/renovate.json5`, and `renovate --platform=local --dry-run=lookup` extracts all 8 images of `images.yaml` with tag and digest (no `jars` or `upstreams` line), reads `ubuntu-24.04-arm` in `mirror-images.yml` through the `github-runners` datasource (it offers `26.04-arm`), and marks every action pin `disabled`.
- The mirror runs on a Renovate PR: `mirror-images.yml` triggers on `pull_request` with `paths: [undercurrents/platform/images.yaml]`, and its fork guard passes because Renovate pushes its branches to this repo.
- Left unticked, only GitHub can show them: a real digest bump PR and the mirror run on it, the Dependency Dashboard and its abandoned list, and the weekly run of `.github/workflows/dependency-health.yml`. All need the Renovate GitHub app installed and the branch pushed.
- `bake check-archived-repos` ran here against real GitHub: none of the 8 upstream repos is archived.
- The weekly workflow opens its issues through a PR from branch `dependency-health/archived-repos` against `develop`, so it needs the repo setting "Allow GitHub Actions to create and approve pull requests". A PR opened with `GITHUB_TOKEN` starts no other workflow.
