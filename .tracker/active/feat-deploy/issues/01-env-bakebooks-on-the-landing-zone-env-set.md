# 01: Env Bakebooks on the landing zone env set

Status: ready-for-agent

Blocked by: None (can start immediately)

**What to build:** The refactor that makes the rest easy, from `../spec.md` ("Environments and Env Bakebooks"). The root, the site leaf and the object store leaf each choose their bakebook from `ENV` through an Env Bakebook group on bakelib's `GcpLandingZoneEnv`, in run-abc's shape: a `Base…` bakebook, `…D`, `…N` and `…P` subclasses, `EnvBakebooks[Base…]` with `d`, `n` and `p`, and the module's bakebook from `Group.get()`. The root and the site leaf gain the per-env field `site_folder` (`d`, `n`, empty for `p`), not yet used. Every command behaves as before.

**Acceptance:**

- [ ] With `ENV` unset, the root and both leaves run as `d`.
- [ ] `ENV=x` is refused when the bakebook loads, with a message naming `d`, `n` and `p`.
- [ ] Each leaf keeps its own group and imports nothing from the root.
- [ ] Naming functions such as `bucket_name` keep their plain env parameter.
- [ ] `bake e2e` and the e2e test pass unchanged; `ENV=n bake up` still names `n`'s buckets.
- [ ] The env-selection tests run through `bake` (root) and through each leaf's own tests.
- [ ] `bake lint`, `bake test` and `bake foreach test` pass.
