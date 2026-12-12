# 03: Version spike

**What to build:** Proof that one version matrix works together, before any platform code depends on it. On a `prototype/version-matrix` branch that never merges: Spark writes one Iceberg table through Polaris onto RustFS using credentials vended by Polaris, and Trino reads the same rows back. Only the result lands on `develop`: the pinned versions file (every image by tag and digest, plus the Iceberg jar versions) and a short note of what failed along the way.

Blocked by: 01

Status: resolved

- [x] Spark 4.1.4 with Iceberg 1.12.0's 4.1 runtime is tried first; Spark 3.5.10 is used only if 4.1 fails, with the reason written in the note.
- [x] Polaris 1.9.1 with its Postgres metastore, RustFS, and Trino 484 with the REST catalog, OAuth2 and vended credentials.
- [x] Spark gets storage credentials from Polaris, not static keys; the note records whether Trino does too.
- [x] A row written by Spark is read back by Trino with the same values.
- [ ] The versions file and the note merge to `develop`; the spike branch is pushed and never merged.
- [x] The note answers the open facts it touches: Spark 4.1 with Polaris, RustFS STS, RustFS's admin API for users and policies.

## Comments

- The versions file and the note merged to `p0-foundations` (squashed from `t03-version-matrix`). The spike branch `prototype/version-matrix` is local only: not pushed yet, and never merged.
