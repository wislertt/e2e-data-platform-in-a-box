# 15: Daily schedule

Status: needs-triage

Blocked by: 11

**Goal:** `p` advances one logical date every day on its own.

**Demo:** A manual dispatch of the daily schedule runs `p`'s next logical date on the stub chain and publishes the site.

**Includes:**

- A daily schedule in `cd.yml` running `p`'s next logical date on `main`'s code.

**Leaves out:** the P0 milestone squash to `main` (PR 17).

**Acceptance:**

- [ ] The daily schedule runs on `main`'s code only and advances `p` by one logical date.
- [ ] The flow is proven with a manual dispatch on `develop` before the milestone.

**To grill:**

- `main` holds only PR 01 until the milestone, so the schedule has nothing to run before PR 17; whether it stays off until then, or an earlier milestone cuts the CI/CD track to `main`.
