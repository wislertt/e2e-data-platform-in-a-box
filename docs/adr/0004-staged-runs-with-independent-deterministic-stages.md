# Staged runs only, with independent and deterministic stages

## Context

The whole platform at once needs about 25 to 30 GB of memory. A GitHub runner has 16 GB, and a default Docker Desktop VM has less.

## Decision

The only run mode is staged, locally and in CI alike. A stage is a group of services that must run at the same time because they talk to each other: it does one step of the logical date, writes its outputs to shared storage and stops. Each stage is one Compose profile, one `bake e2e` entry point and one CI job, and peaks at 8 GB or less; a stage over the budget splits. Streaming runs as a bounded job that drains to a savepoint, not beside batch.

Each stage needs only its inputs, not the run of the stage before it. Input comes from the chain, from the last saved state, or from a small fixture generated from the seed, and each stage boundary is a contract (a defined set of tables and schemas). A stage's output depends only on its input snapshot, the logical date and its config: the logical date is passed in, seeds are fixed, and comparisons use table contents, not files. A determinism test reruns each stage alone on its saved input and asserts the same output as the chain.

Not built yet: P0 PR 07 adds the first stage entry point and PR 14 measures each stage P0 runs against the budget. Fixtures arrive in P1 and the determinism test in P3.

## Considered options

- **The whole platform up at once.** Rejected: it fits neither a free runner nor a laptop's default Docker VM.
- **Streaming running beside batch.** Rejected: the two together exceed one runner's memory. Event-to-alert latency is still real and measured inside stage 1.
- **Stages that only run in the chain.** Rejected: every change would need the full chain, and PR checks could not test one stage alone on a fixture.
