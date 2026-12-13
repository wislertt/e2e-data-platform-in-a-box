# 15: Daily schedule and milestone

Status: needs-triage

Blocked by: 11

**Goal:** `p` advances every business day on its own, and P0 reaches `main`.

**Demo:** A manual dispatch of the daily schedule runs `p`'s next business day and publishes the site; then `develop` squash-merges into `main` as the P0 milestone.

**Includes:**

- A daily schedule in `cd.yml` running `p`'s next business day on `main`'s code.
- The P0 milestone: `develop` squash-merges into `main` (first real release `v0.1.0`), is deleted and recreated from `main`.

**Acceptance:**

- [ ] The daily schedule runs on `main`'s code only and advances `p` by one business day.
- [ ] The flow is proven with a manual dispatch before the P0 milestone squash.
- [ ] The cut line holds: the hello site deployed to `d`, `n` and `p` from a staged run with state carried between two runs.
