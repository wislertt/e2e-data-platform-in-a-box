<!-- managed by bakefile; run `bake mc view <path>` to see what you may edit -->

# AGENTS.md

A batch and streaming data platform for payments that runs in local Docker and free GitHub Actions. The environments are `d`, `n` and `p` (not dev, staging, prod), chosen by `ENV`, which defaults to `d`.

## Commands

- Quick automated checks (before you commit): `bake lint`.
- Automated checks (before you open a pull request): `bake lint --all-tiers`, then `bake test`.
- Read `CONTRIBUTING.md` before running any other command.

## Read before

- Read `CODING_STANDARDS.md` before writing code or reviewing a diff.
- Read `docs/agents/steering.md` before editing a Steering file.

- Read `docs/reference/architecture.md` before adding or changing a component, stage, bucket, table, topic or CI job.
- Read `docs/reference/roadmap.md` before writing the spec of a phase.
- Read `.tracker/backlog/platform-plan/p0/spec.md` before writing the spec of a P0 PR.
- Read `docs/reference/bake.md` before editing a `bakefile.py` or a managed file.

## Rules

- Branch features from `develop` and open the PR against it at once; only milestone squash merges reach `main`.
- Pass the logical date into a job as input; never read the wall clock in pipeline logic.
- Reach a component only through its standard protocol (S3, Iceberg REST, Kafka, JDBC, OTLP); put product-specific calls in that component's adapter.
- Name every bucket, namespace, table and export with a data prefix: `raw`, `int`, `stg`, `fact`, `dim` or `mart`, and `log` or `exp` outside the catalog.
- Before you open a pull request, also run `bake foreach test`. It runs every leaf's tests and needs Docker running.

## Agent skills

- **Issue tracker**: markdown files in `.tracker/` (committed), not `.scratch/`. Read `docs/agents/issue-tracker.md` before reading or writing a spec or ticket.
- **Triage labels**: canonical names, unchanged. Read `docs/agents/triage-labels.md` before labelling a ticket.
- **Domain docs**: single-context. Read `docs/agents/domain.md` before naming a new class, command, option or step, or exploring code.
- **Debrief**: write one after every Implement, Automated review and review-fix run, and every follow-up session that changes code on a spec's branch, before opening a PR or resolving a ticket. Read `docs/agents/debrief.md` before writing it.
- **Retro**: read "Running a retro" in `docs/agents/steering.md` before a retro; it replaces a skill's own retro steps.
