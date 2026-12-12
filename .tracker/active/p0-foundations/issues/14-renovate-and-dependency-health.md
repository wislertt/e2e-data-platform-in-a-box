# 14: Renovate and dependency health

**What to build:** Dependencies that stay current and warn before they die. Renovate bumps image digests in the versions file in batched weekly PRs (custom regex manager), bumps the pinned runner label (its `github-runners` datasource) and has the `abandonments:recommended` preset on. A weekly archived-repo check in `bakelib_next` looks up the upstream repo behind each pinned dependency and opens a `.tracker/` issue for any that is archived.

Blocked by: 04, 06

Status: ready-for-agent

- [ ] Renovate opens a digest bump PR for the versions file, and the mirror runs on it.
- [ ] Renovate recognises the `ubuntu-24.04-arm` label.
- [ ] The Dependency Dashboard lists abandoned packages.
- [ ] The archived-repo check is generic (repos passed in), tested against a fake `gh`, and opens one `.tracker/` issue per finding without duplicates on re-runs.
- [ ] The check runs on the weekly schedule.
