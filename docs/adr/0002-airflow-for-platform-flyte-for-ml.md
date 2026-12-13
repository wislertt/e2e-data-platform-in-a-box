# Airflow for the platform, Flyte for AI/ML

## Context

Two kinds of work need orchestration: the platform's daily pipelines, one logical date per run (ingest, transform, publish), and the ML work (training, scoring, drift, Text-to-SQL evals). Inside one run, `bake` already sequences the stages, so an orchestrator schedules the work inside a stage.

## Decision

Airflow 3 orchestrates the platform from `undercurrents/orchestration/`, starting in P1; P0 has no orchestrator and `bake` runs the stub jobs. Flyte runs the AI/ML layer from `consumer/ml/`, owned by the ML side, and Airflow triggers it when the day's facts are published.

Not built yet: Airflow arrives in P1, Flyte in P4. Whether Flyte stays is one of the roadmap's [open questions](../../.tracker/backlog/platform-plan/notes.md#open-questions): its local setup runs Kubernetes inside Docker, the heaviest part of the stack, and it barely appears in job postings.

## Considered options

- **Dagster.** Rejected: Prefect agreed to acquire it in July 2026, so its future is unclear.
- **Prefect, Kestra, Temporal.** Rejected for Airflow; no reason beyond the pick was recorded.
- **One orchestrator for both.** Rejected: the ML layer is a consumer with its own owner, so its workflows live with it in `consumer/ml/`.
