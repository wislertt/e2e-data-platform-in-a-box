# 14: Dependency health

**What to build:** Renovate's `abandonments:recommended` preset and the runner label bump, and a weekly archived-repo check in `bakelib_next` that looks up the upstream repo behind each pinned dependency and opens a `.tracker/` issue for any that is archived.

Blocked by: 04

Status: needs-triage

- [ ] The Dependency Dashboard lists abandoned packages.
- [ ] The check is generic, tested against a fake `gh`, and opens one issue per finding without duplicates on reruns.
- [ ] The check runs from `cd.yml` on the weekly schedule.
