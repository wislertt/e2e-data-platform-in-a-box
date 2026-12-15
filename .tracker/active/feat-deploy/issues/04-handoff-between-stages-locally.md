# 04: Handoff between stages, locally

Status: ready-for-agent

Blocked by: 01

**What to build:** From `../spec.md` ("Handoff between stages"). `bake handoff save --to DIR` stops the core and writes one archive per volume of the core's Compose project into `DIR`. `bake handoff load --from DIR` refuses while the core is running, then replaces the core's volumes with those archives, so the next `bake e2e <stage>` starts on top of them. Both reach the volumes through the Compose project, not through any component's product API.

**Acceptance:**

- [ ] The e2e test runs `2-batch`, `handoff save`, `down --volumes`, `handoff load`, `5-site`, and the page shows the same row count and last logical date as the unbroken chain.
- [ ] `handoff load` with the core running fails, says why, and leaves the volumes untouched.
- [ ] `handoff save` takes every volume of the core's Compose project, so a volume PR 05 adds joins without a change.
- [ ] `bake e2e` without a stage behaves as before: the core stays up locally and nothing is saved.
- [ ] `bake lint`, `bake test` and `bake foreach test` pass.
