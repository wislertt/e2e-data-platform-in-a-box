# Spec: Object store (P0 PR 03)

Status: ready-for-agent

Branch: `feat/object-store`, from `develop`. Absorbs the seed `.tracker/backlog/platform-plan/p0/prs/03-object-store.md` (grilled 2026-12-13). P0 map: `.tracker/backlog/platform-plan/p0/spec.md`. Architecture: `docs/reference/architecture.md`; reasons in ADR 0004 (staged runs) and ADR 0007 (swappable components).

## Problem Statement

The repo has bake tooling, CI and docs, but no platform: nothing starts, and there is no example of what a component looks like. Every later P0 PR (Terraform, catalog, scoped credentials, Spark, Trino, the site) needs an object store to stand on, and each one will copy whatever shape the first component sets: where its code lives, how it starts and stops, how its images are pinned, how its tests run locally and in CI.

The first pass on `backup/p0-foundations` had a working RustFS, but everything sat in one root bakebook with no leaves, the image code mixed in the mirror and the archived-repo check, and its store tests needed the whole core (Terraform, Polaris) before they could run. If the shape is wrong here, PRs 04 to 15 inherit it.

## Solution

One PR brings up RustFS as the object store component and sets the component shape.

- `bake up` starts the core, which in this PR is only the object store; `bake down [--volumes]` stops it. Running `bake up` again changes nothing.
- The object store is its own leaf, with one subfolder per option. RustFS is the only option for now; PR 13 adds SeaweedFS beside it. `OBJECT_STORE` picks the option.
- The object store leaf pins its own images by tag and digest in its own pin file, and Compose reads them from an env file the leaf's `up` generates.
- The object store's tests talk only S3 to whichever option `OBJECT_STORE` names, so PR 13 reruns them unchanged on SeaweedFS.
- CI lints and tests every leaf on the arm runner, and a test keeps the CI pattern honest.
- The architecture doc, `AGENTS.md` and `CONTRIBUTING.md` are updated to describe the commands as built.

## User Stories

Starting and stopping

1. As the developer, I want `bake up` to start the core of the platform, so that I can work on the platform with one command.
2. As the developer, I want a second `bake up` to change nothing, so that I can run it whenever I am unsure without breaking a running store.
3. As the developer, I want `bake down` to stop everything `bake up` started in one go, so that I never hunt for stray containers.
4. As the developer, I want `bake down --volumes` to also delete the data, so that I can start over from empty.
5. As the developer, I want `bake up` to start only the core and never the whole platform, so that it always fits my laptop and a runner.
6. As the developer, I want `bake up` to be a stepped command with named steps in run order (`object-store` for now), so that later PRs add steps (Terraform, catalog) without changing how I call it.
7. As the developer, I want `bake up --plan` to list the steps without running them, so that I can see what `up` will do.
8. As the developer, I want to run only some steps with the stepped-command flags (`--no-tiers --include <name>`), so that I can redo one step without the rest.
9. As the developer, I want the setup steps of `up` unnumbered, so that inserting a step never renames the others and a step is never confused with a numbered stage.
10. As the developer, I want each component leaf to have its own `up` and `down`, so that I can start one component on its own, as I would in its own repo.
11. As the developer, I want the root `up` and `down` to call the leaves' `up` and `down` in dependency order (and reverse), so that the root holds the order and the leaves hold the how.

Worktrees and ports

12. As the developer, I want every component to share one Compose project whose name comes from the environment and the worktree path, so that two worktrees running `bake up` at once never share containers or volumes.
13. As the developer, I want services to bind random host ports on localhost, so that two worktrees never clash on a port.
14. As the developer, I want `bake` and the tests to find a service's port from Compose, so that nothing hard-codes a host port.

Object store

15. As the developer, I want the object store as one leaf with one subfolder per option, so that PR 13 adds SeaweedFS beside RustFS without moving anything.
16. As the developer, I want one setting, `OBJECT_STORE` (default `rustfs`), to pick the option, so that swapping a dead store is a config change.
17. As the developer, I want an unknown `OBJECT_STORE` to fail with the list of options, so that a typo never silently starts the wrong store.
18. As the developer, I want everything RustFS-specific behind the object store's adapter, so that the rest of the code speaks only S3.
19. As the developer, I want the adapter to hold only what this PR needs (the option's name, its Compose file, its root keys), so that it grows with the PRs that need more (IAM in PR 06, the state volume in PR 10).
20. As the developer, I want the store's root keys to be fixed local-only values passed to Compose by `bake`, so that P0 needs no secrets and a reused data volume keeps working.

Images

21. As the developer, I want each component leaf to pin its own images by tag and digest in its own pin file, so that each leaf stands for one real repo and no repo exists only to hold other repos' pins.
22. As the developer, I want the object store's pin file to hold only RustFS, so that each PR pins only the images its own components start.
23. As the developer, I want the pin code inline in the object store leaf until a second component needs it, so that nothing is extracted before it repeats.
24. As the developer, I want the object store leaf's `up` to write its Compose env file, so that local runs and CI pull the same digests.
25. As the developer, I want every `bake up` to regenerate the env file first, so that I never run a stale image list.
26. As the developer, I want each image named `<IMAGE_REGISTRY>/<repository>:<tag>@<digest>`, with an empty `IMAGE_REGISTRY` naming the pinned upstream ref, so that the GHCR mirror in PR 12 is a setting, not a code change.
27. As the developer, I want a check in the leaf's tests that fails on a Compose service in the leaf with a hard-coded image or an image variable the leaf's pin file does not define, so that no image escapes the pin.
28. As the developer, I want the generated env file gitignored, so that it never drifts from the pin file in git.

Tests

29. As the developer, I want the object store's tests to talk only S3, so that the same tests check SeaweedFS in PR 13.
30. As the developer, I want those tests to cover a second `up` changing nothing, creating and listing a bucket, put then get, and a refused second conditional PUT, so that PR 04's Terraform locking stands on a checked feature.
31. As the developer, I want the object store's tests to run in their own Compose project, so that a store I have running, and its data, are never touched.
32. As the developer, I want a test that two worktrees can run `bake up` at once, so that the worktree claim is proven, not assumed.
33. As the developer, I want root `bake test` to stay fast and free of Docker, so that the quick check before a commit stays quick.
34. As the developer, I want each leaf's lint and tests to run through `bake foreach lint` and `bake foreach test`, so that no new command is needed and every leaf is covered the same way.

CI

35. As the developer, I want one workflow that runs `bake foreach lint` then `bake foreach test` on `ubuntu-24.04-arm`, called from `ci.yml` and `cd.yml`, so that the leaves are checked on every PR and on `main`, on the same architecture as my Mac.
36. As the developer, I want CI to pull upstream images with an empty `IMAGE_REGISTRY` until the mirror exists, so that this PR needs no registry and no secret.
37. As the developer, I want a test of the CI pattern (only `ci.yml`, `cd.yml`, `semantic-pull-request.yml` and `security.yml` have their own trigger; every other workflow is called from `ci.yml` or `cd.yml`; CI cancels a superseded run; CD never cancels), so that a new workflow cannot break the pattern unnoticed.
38. As the developer, I want CI and CD never to call `up` or `down` directly, so that every CI job owns its own lifecycle and cleans up after itself.

Docs and later PRs

39. As an agent, I want the architecture doc to describe the commands as built (no `bake conformance`, `up` and `down` for the core only, leaves tested through `bake foreach`), so that the doc I must read before adding a component matches the code.
40. As an agent, I want `AGENTS.md` and `CONTRIBUTING.md` to say `bake foreach test` runs before a PR and needs Docker, so that I run the checks CI runs.
41. As the developer, I want the architecture doc to record that a stage is named `<number>-<short name>` (`2-batch`) everywhere, with no bare alias, so that PR 07 starts from a settled name.
42. As the developer, I want the shape of `bake e2e` (core up, then each stage started, worked and stopped, then core down, stopping only what it started) recorded as intent for PR 07, so that this PR's `up` and `down` fit it.

## Implementation Decisions

Layout

- One new Python leaf under `undercurrents/platform/`: `object-store/` (package `object_store`), with its own `pyproject.toml`, environment, tests and pin file, linked from the root by an editable path source, as `bakelib_next` is. The package name follows the folder name. A separate `images/` leaf was built first and removed (ticket 06): each leaf stands for one real repo, and a repo that only holds other repos' pins does not match real practice.
- The root MetaBakebook lists component leaves directly as sub bakebooks. `undercurrents/platform/` is a grouping folder with no bakebook; nesting comes only when a stage folder groups several leaves.
- Nothing of the component shape goes to `bakelib_next` in this PR; it is extracted when Postgres and Polaris repeat it in PR 05. The pin code stays inline in the object store leaf for the same reason; when the second component needs it, it moves to shared code of this platform (never `bakelib_next`, as it is not bakefile's), and a repo-wide guard comes with it.

Commands

- Root `up`: a stepped command (bakefile's `stepped_command`) with one step, `object-store`, which calls the leaf's `up`. Idempotent. Later PRs append steps.
- Root `down [--volumes]`: a plain command that stops the shared Compose project, and with `--volumes` deletes its volumes.
- Root `test`: the root's own tests (the CI-pattern test) and `bakelib_next`'s tests; no Docker.
- The object store leaf's bakebook: `up` (write the image env file, start, wait healthy), `down [--volumes]`, `test`.
- Leaf lint and tests run through MetaBakebook's built-in `foreach` (`bake foreach lint`, `bake foreach test`); the root declares both as foreach commands.
- `bake up <stage>`, `bake e2e` and stage naming are not built here.

Object store

- An `ObjectStore` protocol: the option's name, its Compose file, its root user and secret. `get_store(name)` returns the adapter for `OBJECT_STORE` (default `rustfs`) and raises on an unknown name with the sorted list of options.
- The RustFS option: a Compose service for the store only (no admin CLI), its data volume, a health check, its S3 port bound to a random localhost port, and root keys `rustfsadmin`/`rustfsadmin` marked as the keys of a throwaway local store.
- Compose project name: the environment code plus a short hash of the worktree path (for example `dpbox-d-3fa1`). Every component's Compose file joins that project. Ports are read back with `docker compose port`.

Images

- The object store's pin file (`object_store/images.yaml`) holds `images:` only, with the RustFS entry by tag and digest. `upstreams:` arrives in PR 12, the RustFS admin CLI image in PR 06; the Iceberg jars go in the pin file of the leaf that uses them (PR 07); the loader accepts missing sections.
- The pin code (`object_store/images.py`): parse `repository:tag@digest`, render one `IMAGE_<KEY>=<ref>` line per image under `IMAGE_REGISTRY` (empty means the upstream ref), and a guard that lists every Compose service under a folder whose `image:` is not exactly `${IMAGE_<KEY>:?…}` or names a key the pin file lacks. The leaf's tests run the guard over the leaf's own folder. No mirror or crane code.
- The env file (`object_store/.env.images`) is written beside the pin file, gitignored, regenerated by every leaf `up`, and passed to Compose with `--env-file`.

CI

- A new `leaves.yml`, `workflow_call` only, called from the "additional jobs" of `ci.yml` and `cd.yml`. It runs `bake foreach lint` then `bake foreach test` on `ubuntu-24.04-arm`, with an empty `IMAGE_REGISTRY`, on every PR (no path filter yet) and no disk clean-up step.
- The managed `test.yml` and `lint.yml` stay as they are.

Docs

- `docs/reference/architecture.md`: the "bake" section drops `conformance` from the planned root commands and says leaves are linted and tested through `bake foreach`; `up` and `down` start and stop the core only; "Running end to end" says stages are named `<number>-<short name>` everywhere, with how `e2e` picks one left to PR 07's grill; "Swappable components" drops `bake conformance runs it`.
- `AGENTS.md` and `CONTRIBUTING.md` (through their bake-managed editable sections): `bake foreach test` before opening a PR, and it needs Docker.

Port from `backup/p0-foundations`, trimmed to the above: the pin file, the images module and its tests, the RustFS Compose service, the store protocol and RustFS adapter, the conditional-PUT test, the workflow test.

## Testing Decisions

- A good test drives the same command a developer or CI runs and asserts on what a user can observe: a running store answering S3, the env file's contents, a check that fails on a broken repo file. It never asserts on internal calls, Compose internals or container IDs.
- Seam 1, the object store leaf (the main acceptance test), run by `bake foreach test`: in its own Compose project, run the leaf's `up` twice and `down --volumes` at the end; with a plain S3 client against the port Compose reports, assert that the second `up` changes nothing, a bucket can be created and listed, put then get returns the same bytes, and a second conditional PUT (`If-None-Match: *`) of the same key is refused with `PreconditionFailed` while the first object stays. An unknown `OBJECT_STORE` fails with the list of options. The tests read `OBJECT_STORE` and never call RustFS-specific code, so PR 13 reruns them on SeaweedFS.
- Seam 2, the env file the leaf's `up` writes: with `IMAGE_REGISTRY` set, each line is `<registry>/<repository>:<tag>@<digest>`; with it empty, the pinned upstream ref.
- Seam 3, repo checks: the Compose guard over every Compose file in the object store leaf (and once against a deliberately bad file), in the leaf's tests; the CI pattern over `.github/workflows/`, in root `bake test`.
- Seam 4, two worktrees: add a temporary second worktree, run `bake up` in both, assert both stores are healthy at once with different projects and ports, and that `down --volumes` in one leaves the other running. It runs with the object store leaf's tests.
- Prior art: `backup/p0-foundations` `tests/conformance/` (the session fixture that runs `bake up` twice in a throwaway project and `down --volumes` at the end), `tests/test_images.py` and `tests/test_workflows.py`; bakefile's own CLI-level tests against a temporary repo.

## Out of Scope

- Terraform and buckets by naming convention (PR 04).
- Postgres, Polaris and any catalog round trip (PR 05).
- Store users, policies, STS and the admin CLI image (PR 06).
- Stages, `bake up <stage>`, `bake e2e` and stage short names (PR 07).
- State volumes between CI jobs and the state store (PRs 10 and 11).
- The GHCR mirror, Renovate, the archived-repo check, the Iceberg jar pins and `upstreams:` (PRs 07 and 12).
- SeaweedFS and the compat job (PR 13).
- Path filters and disk clean-up in CI.
- Extracting the component shape into `bakelib_next` (PR 05 at the earliest).

## Further Notes

- The roadmap lists "RustFS refuses a second conditional PUT" as expected, not proven; this PR's conditional-PUT test reconfirms it, and PR 04 reconfirms Terraform locking on top.
- If RustFS fails a must-pass check, swap the primary to SeaweedFS rather than add product-specific workarounds (P0 spec, Further Notes).
- "Conformance" stays ADR 0007's idea (the same tests pass on every option); it is not a command or folder name.
- Arm64 images exist for every P0 service (roadmap, facts checked 2026-12-11), and the first pass ran RustFS on `ubuntu-24.04-arm`.
