# Swappable components behind protocol seams, one primary option produces fixtures

## Context

Components die under a project like this one: MinIO's community image is gone, Debezium left Docker Hub. A dead component should cost a config change, not a rewrite.

## Decision

Components meet only through standard protocols: S3, Iceberg REST, the Kafka protocol, JDBC and OTLP. A product-specific feature is allowed only behind that component's adapter, and the README lists it as migration debt. One setting picks each option (for example `OBJECT_STORE=rustfs|seaweedfs`), with its Compose service, config fragment and adapter steps. One conformance suite per protocol runs against every option; for S3 it covers buckets, conditional writes (Terraform locking), STS, and a Polaris write and read.

One primary option runs the daily chain and is the only one that produces fixtures, so results stay comparable and deterministic. Backup options run in a weekly compat job and on PRs that touch the platform. In P0 the object store is the only component with a tested backup: RustFS is primary, SeaweedFS the backup. Each other component's backup is decided at its phase start.

Not built yet: P0 PR 03 adds RustFS and the S3 contract tests, PR 13 adds SeaweedFS and the compat job.

## Considered options

- **Product-specific features used freely.** Rejected: a dead product would mean a rewrite.
- **A tested backup for every component now.** Rejected: each backup costs a conformance run and an adapter; the rest keep the protocol seam with no second option until there is a reason.
- **Backups in the daily chain or producing fixtures.** Rejected: it doubles every run and makes outputs depend on which option ran.
- **MinIO, Garage or Ceph RGW as the object store.** Rejected: MinIO's community edition is archived, Garage has no STS, and Ceph RGW is too heavy.
