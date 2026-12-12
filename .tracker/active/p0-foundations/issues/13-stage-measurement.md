# 13: Stage measurement

**What to build:** The runner budget, enforced. Minimal Compose profiles for stages 1 to 5 with their real pinned images (stages without pipelines yet run idle plus a smoke workload). `bake measure` for a stage samples container stats and disk while it runs and writes a JSON file (peak memory per container, total peak, image disk, duration) plus a job summary table. A stage whose total peak exceeds 8 GB fails the job.

Blocked by: 06, 09

Status: resolved

- [ ] Every stage profile has a measurement file from CI.
- [ ] The job summary shows one table per stage.
- [x] A test with a deliberately low budget proves the over-budget failure.
- [ ] The images for stages 1, 3 and 4 are in the versions file and mirrored.
- [x] Any stage over budget is reported as needing a split before its phase starts.

## Comments

- `bake measure --stage <name>` (names as in `bake e2e`: `streaming`, `batch`, `catalog`, `ai`, `site`) brings up a throwaway core (Compose project `e2e-measure`), runs the stage's workload while `DockerProbe` samples `docker stats`, writes `measurements/<stage>.json`, appends a table to `$GITHUB_STEP_SUMMARY` when set, and removes the project with its volumes. `--budget-gb` (or `MEASURE_BUDGET_GB`, default 8) sets the budget; over it, the command fails after writing the file, with "it needs a split".
- Proven locally: `tests/test_measure.py` drives the seam with fake probes (total peak is the largest concurrent sum, the JSON and summary table, the over-budget failure after the file is written, the `docker stats` parsing and retry). `tests/e2e/test_measure.py` runs `bake measure --stage ai --budget-gb 0.1` on Docker: it exits non-zero, `ai.json` says `over_budget`, and no container of the project is left.
- Measured locally on 2026-12-12 (Docker Desktop on an arm64 Mac, 7.65 GiB for Docker, upstream images with `IMAGE_REGISTRY=`). Total peak includes the core (store, Polaris, its Postgres). None is over 8 GB, so no stage needs a split yet:

| Stage     | Total peak | Largest containers                                              | Image disk | Duration |
| --------- | ---------: | --------------------------------------------------------------- | ---------: | -------: |
| streaming |    3.04 GB | Debezium Connect 1080 MB, Flink JobManager 576 MB, Kafka 570 MB |    9.49 GB |     41 s |
| batch     |    2.47 GB | Trino 1063 MB, Spark 994 MB                                     |    7.97 GB |     41 s |
| catalog   |    3.75 GB | OpenSearch 1678 MB, OpenMetadata 1515 MB                        |    6.57 GB |     71 s |
| ai        |    1.13 GB | Feast 509 MB, Ollama 142 MB (no model loaded)                   |   11.71 GB |     20 s |
| site      |    1.83 GB | Grafana 672 MB, Astro build 550 MB                              |    5.84 GB |     24 s |

- The stage 4 figure leaves out an Ollama model and the training tool (not picked yet), so P4 re-measures it first. Stage 1 has no Go service, simulator, market connector or scoring service yet (no images before P2 and P4).
- The images for stages 1, 3 and 4 (plus Prometheus and Grafana for stage 5) are in `undercurrents/platform/images.yaml` with tag, digest and upstream repo. Left unticked, only GitHub can show them: the mirror copying them to GHCR (on the push that changes `images.yaml`), the `measure-stages` jobs on `ubuntu-24.04-arm` producing one artifact per stage, and the run's summary showing one table per stage. Local Docker on macOS can differ from the runner (memory reporting, VM size), so the CI numbers are the ones that count.
- On the first PR run, `measure-stages.yml` and `mirror-images.yml` start together, so a measure job can pull a new image before the mirror has copied it and fail; rerun it after the mirror finishes.
