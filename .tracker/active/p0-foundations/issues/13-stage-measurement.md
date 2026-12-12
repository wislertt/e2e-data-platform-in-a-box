# 13: Stage measurement

**What to build:** The runner budget, enforced. Minimal Compose profiles for stages 1 to 5 with their real pinned images (stages without pipelines yet run idle plus a smoke workload). `bake measure` for a stage samples container stats and disk while it runs and writes a JSON file (peak memory per container, total peak, image disk, duration) plus a job summary table. A stage whose total peak exceeds 8 GB fails the job.

Blocked by: 06, 09

Status: ready-for-agent

- [ ] Every stage profile has a measurement file from CI.
- [ ] The job summary shows one table per stage.
- [ ] A test with a deliberately low budget proves the over-budget failure.
- [ ] The images for stages 1, 3 and 4 are in the versions file and mirrored.
- [ ] Any stage over budget is reported as needing a split before its phase starts.
