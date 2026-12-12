# 11: Milestone deploy and daily schedule

**What to build:** The deploys that run without a PR: a push to `main` (a milestone) deploys `d`, `n` and `p`; a daily schedule runs `p`'s next business day on `main`'s code and publishes the site; a weekly schedule exists for the compat run, the dependency check and the mirror catch-up (filled in by tickets 12 and 14).

Blocked by: 10

Status: ready-for-agent

- [ ] A push to `main` deploys all three environments, taking each env lock in turn.
- [ ] The daily schedule runs on `main`'s code only and advances `p` by one business day.
- [ ] The weekly schedule runs the mirror catch-up; its other jobs are wired when their tickets land.
- [ ] The flow is proven with a manual dispatch before the P0 milestone squash.
