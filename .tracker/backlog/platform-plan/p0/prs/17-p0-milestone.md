# 17: P0 milestone

Status: needs-triage

Blocked by: 09, 12, 13, 14, 15

**Goal:** P0 reaches `main` once the real chain has replaced every stub.

**Demo:** `develop` squash-merges into `main` as `v0.1.0`; the push deploys `d`, `n` and `p`, and the next daily run advances `p`.

**Includes:**

- The P0 milestone: `develop` squash-merges into `main` (first real release `v0.1.0`), is deleted and recreated from `main`.

**Decided:**

- No earlier, smaller `v0.1.0` milestone: the P0 plan stays as written (2026-12-23).

**Acceptance:**

- [ ] The cut line holds: the hello site deployed to `d`, `n` and `p` from a staged run with state carried between two runs.
- [ ] The daily schedule runs from `main` and advances `p` by one logical date.
