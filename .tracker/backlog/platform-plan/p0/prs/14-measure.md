# 14: Measure

Status: needs-triage

Blocked by: 09

**Goal:** Each stage's memory footprint measured against the 8 GB runner budget.

**Demo:** `bake measure <stage>` writes a JSON report and a job summary table for each stage P0 runs.

**Includes:**

- `bake measure <stage>`: the stage's Compose profile with its real images, idle and under a smoke workload.
- JSON per stage (peak memory per container, total peak, image disk, duration) and a job summary table.
- The job fails when the total peak exceeds 8 GB.

**Leaves out:** stages P0 does not run (1, 3 and 4). Each later phase measures its own stage when it builds it, with its own images.

**Acceptance:**

- [ ] Each stage P0 runs (batch and site, on the core) has a measurement file from CI.
- [ ] A test with a deliberately low budget proves the over-budget failure.

**To grill:**

- Scope assumed: only the stages P0 runs, no P2 to P4 images. `backup/p0-foundations` pinned those early just to measure them. Confirm.
