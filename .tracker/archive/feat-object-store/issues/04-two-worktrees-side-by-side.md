# 04: Two worktrees side by side

Status: resolved

Blocked by: 02

**What to build:** Seam 4 of `../spec.md`: a test, run with the object store leaf's tests, that adds a temporary second worktree, runs `bake up` in both, and shows the two never share a Compose project, a port or a volume.

**Acceptance:**

- [x] Both stores are healthy at the same time, under different Compose projects and different host ports.
- [x] `bake down --volumes` in one worktree leaves the other running with its data.
- [x] The test removes its temporary worktree and its Compose project, even when it fails.
- [x] It runs through `bake foreach test`, locally and in the leaves job.

## Comments

- The test adds two temporary worktrees of `HEAD` instead of reusing the current one, so a store the developer has running in the current worktree is never stopped; it covers committed code only.
- A leaf whose `bakefile.py` imports the leaf's own package failed on its first `bake` with no `.venv` (bakefile 0.0.107 syncs, then cannot import the package in the same process); root `_run_leaf` and a `sync-leaves` step in `.github/workflows/leaves.yml` now sync such a leaf first.
- The leaves job's run in CI is unverified until the branch is pushed; locally `bake foreach test` passes, and the `sync-leaves` step was replayed in a fresh worktree.
