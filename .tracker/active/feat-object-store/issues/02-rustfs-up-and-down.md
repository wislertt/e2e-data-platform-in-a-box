# 02: RustFS up and down, with the object store's tests

Status: resolved

Blocked by: 01

**What to build:** The object store leaf from `../spec.md` ("Object store", "Commands"): the `ObjectStore` adapter protocol, `get_store(OBJECT_STORE)` and the RustFS option (its Compose service, data volume, health check, fixed local-only root keys), with the leaf's own `up`, `down [--volumes]` and `test`. Root `bake up` becomes a stepped command with the unnumbered steps `images-env` then `object-store`; root `bake down [--volumes]` stops the shared Compose project. Every component joins one Compose project named from `ENV` plus a short hash of the worktree path, with ports bound to random localhost ports and read back from Compose. The object store's tests (seam 1 in the spec) talk only S3 and run in their own Compose project.

**Acceptance:**

- [x] `bake up` starts RustFS and waits until it is healthy; a second `bake up` changes nothing.
- [x] `bake up --plan` lists `images-env` then `object-store`.
- [x] `bake down` stops it; `bake down --volumes` also deletes its data.
- [x] An unknown `OBJECT_STORE` fails with the list of options.
- [x] Through `bake foreach test`, against the port Compose reports: a bucket can be created and listed, put then get returns the same bytes, and a second conditional PUT of the same key is refused with `PreconditionFailed` while the first object stays.
- [x] The tests use their own Compose project, so a running `bake up` and its data are untouched.
- [x] Nothing outside the RustFS option's subfolder names RustFS.
- [x] `bake lint` and `bake test` pass.
