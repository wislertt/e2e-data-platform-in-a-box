# Ephemeral CI platform with state kept only for `p`

## Context

The repo must cost $0, and nothing may run 24/7. GitHub's free services are the only cloud: Actions, Pages, GHCR and Releases. Yet the public site has to grow by one logical date per run, so something must survive from one run to the next.

## Decision

The platform exists only during a run. CI brings it up from Docker images, runs the logical date, publishes the static site to GitHub Pages and tears everything down.

State is the set of volumes a run leaves behind: the object store, Polaris's Postgres, a dump of the OLTP Postgres and the simulator's position. Only `p` keeps it between runs, as an asset of one `state` GitHub release. `p` keeps its last 3 assets and can roll back to an older one, so a bad run never forces a rebuild from the seed. `d` and `n` get fresh data from `p` on every deploy and keep their final state only as a 7-day Actions artifact. A state store with a `local` backend (default) and a `github-release` backend gives the same flow with and without GitHub.

P0 PR 10 deploys `d`, `n` and `p` from CI, each keeping its final state as a 7-day Actions artifact. Not built yet: PR 11 adds the state store and `p`'s `state` release; until then every deploy starts from the seed, and `d` and `n` do until stage 0 arrives in P1.

## Considered options

- **A long-running host for the platform.** Rejected: it costs money and runs 24/7.
- **Persistent state for `d` and `n` too.** Rejected: they are refreshed from `p` on every deploy, so their own state would be a second history that drifts from `p`.
- **Actions artifacts or the Actions cache for `p`.** Rejected: both expire, and `p`'s history must outlive any retention window.
