# 05: Postgres

**What to build:** Polaris's Postgres as its own component, in the shape ticket 04 set: a leaf folder, its Compose service, `bake up` and `bake down`, its tests in CI, and its part of the deploy.

Blocked by: 04

Status: needs-triage

- [ ] `bake up` brings up Postgres beside the object store; a rerun is a no-op.
- [ ] Its tests pass locally and in CI.
- [ ] Each deploy to `d`, `n` and `p` brings it up.
