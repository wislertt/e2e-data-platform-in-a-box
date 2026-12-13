# 05: Catalog

Status: needs-triage

Blocked by: 04

**Goal:** Polaris on its own Postgres, set up as the Iceberg REST catalog `pay`.

**Demo:** A table created through Polaris writes, then reads back.

**Includes:**

- Postgres as its own leaf, in PR 03's shape. In P0 its only user is Polaris.
- The Postgres roles in Terraform `core`.
- Polaris on Postgres, in PR 03's shape.
- An idempotent `bake` step through Polaris's REST API: catalog `pay`, its six namespaces (each located in its prefix's bucket), the `sa-*` principals and their grants.
- Polaris reaches the store with one static store key for now.

**Leaves out:** STS and credential vending (PR 06), Spark and Trino (PRs 07 and 08).

**Acceptance:**

- [ ] `bake up` brings up Postgres and Polaris beside the store; a rerun is a no-op.
- [ ] A rerun of the setup step reports nothing changed.
- [ ] A table written through Polaris reads back.

**To grill:**

- The test client for the round trip (PyIceberg is the likely pick, since it speaks Iceberg REST with no JVM).
- The static store key: assumed acceptable because it is local only and PR 06 removes it. Confirm.
- Port from `backup/p0-foundations`: the Polaris and Postgres services, the setup step and its tests.
