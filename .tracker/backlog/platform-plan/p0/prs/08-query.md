# 08: Query

Status: needs-triage

Blocked by: 07

**Goal:** Trino reads what Spark wrote, completing the stage 2 stub.

**Demo:** After the batch stage, Trino returns the day's row from `raw.hello`.

**Includes:**

- Trino in the batch stage's profile, on the REST catalog with OAuth2 and vended credentials.
- The read-back check at the end of the stage.
- Trino pinned in its leaf's pin file.

**Leaves out:** dbt (P1).

**Acceptance:**

- [ ] Trino reads `raw.hello` through Polaris.
- [ ] The stage fails if Trino's read disagrees with what Spark wrote.

**To grill:**

- Whether this stays its own PR or folds into PR 07 (split by default, to keep one component per PR).
