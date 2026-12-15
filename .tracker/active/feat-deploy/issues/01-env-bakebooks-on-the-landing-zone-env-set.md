# 01: Env Bakebooks on the landing zone env set

Status: resolved

Blocked by: None (can start immediately)

**What to build:** The refactor that makes the rest easy, from `../spec.md` ("Environments and Env Bakebooks"). The root, the site leaf and the object store leaf each choose their bakebook from `ENV` through an Env Bakebook group on bakelib's `GcpLandingZoneEnv`, in run-abc's shape: a `Base…` bakebook, `…D`, `…N` and `…P` subclasses, `EnvBakebooks[Base…]` with `d`, `n` and `p`, and the module's bakebook from `Group.get()`. The root and the site leaf gain the per-env field `site_folder` (`d`, `n`, empty for `p`), not yet used. Every command behaves as before.

**Acceptance:**

- [x] With `ENV` unset, the root and both leaves run as `d`.
- [x] `ENV=x` is refused when the bakebook loads, with a message naming `d`, `n` and `p`.
- [x] Each leaf keeps its own group and imports nothing from the root.
- [x] Naming functions such as `bucket_name` keep their plain env parameter.
- [x] `bake e2e` and the e2e test pass unchanged; `ENV=n bake up` still names `n`'s buckets.
- [x] The env-selection tests run through `bake` (root) and through each leaf's own tests.
- [x] `bake lint`, `bake test` and `bake foreach test` pass.

## Comments

- The site leaf has no Python tests of its own (its `bake test` runs the TypeScript tests), so its env selection tests live in the root's `tests/test_site_leaf.py`, beside its other bakefile tests. The object store leaf's are in its own `tests/test_env.py`.
