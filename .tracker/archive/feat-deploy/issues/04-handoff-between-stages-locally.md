# 04: Handoff between stages, locally

Status: resolved

Blocked by: 01

**What to build:** From `../spec.md` ("Handoff between stages"). `bake handoff save --to DIR` stops the core and writes one archive per volume of the core's Compose project into `DIR`. `bake handoff load --from DIR` refuses while the core is running, then replaces the core's volumes with those archives, so the next `bake e2e <stage>` starts on top of them. Both reach the volumes through the Compose project, not through any component's product API.

**Acceptance:**

- [x] The e2e test runs `2-batch`, `handoff save`, `down --volumes`, `handoff load`, `5-site`, and the page shows the same row count and last logical date as the unbroken chain.
- [x] `handoff load` with the core running fails, says why, and leaves the volumes untouched.
- [x] `handoff save` takes every volume of the core's Compose project, so a volume PR 05 adds joins without a change.
- [x] `bake e2e` without a stage behaves as before: the core stays up locally and nothing is saved.
- [x] `bake lint`, `bake test` and `bake foreach test` pass.

## Comments

- The archives are `<volume>.tar`, one per volume labelled with the core's Compose project, keyed by the volume's name in its Compose file; `load` recreates each under the name Compose gives it, recorded in `volumes.json` by `save`. The tar runs in a BusyBox image pinned in the root `images.yaml`.
- `handoff save` refuses a folder that is not empty, and `handoff load` refuses a folder with no archives, so a wrong path never wipes the volumes.
- `load` refuses while the project has any container, running or stopped: `docker volume rm` fails on a volume a stopped container still holds.
- No test seam covers a second volume (the spec's seams have one store volume). Checked by hand: a labelled `pg-data` volume in a throwaway project went through `save`, removal and `load` with its file intact.
