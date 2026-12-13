# 13: Stage measurement

**What to build:** `bake measure <stage>` brings up a stage's Compose profile with its real images, idle and under a smoke workload, writes a JSON file (peak memory per container, total peak, image disk, duration) and a job summary table, and fails when the total peak exceeds 8 GB. Every stage profile is measured, including those with no pipelines yet.

Blocked by: 11

Status: needs-triage

- [ ] Every stage profile has a measurement file from CI.
- [ ] A test with a deliberately low budget proves the over-budget failure.
- [ ] Any stage over budget is reported as needing a split before its phase starts.
