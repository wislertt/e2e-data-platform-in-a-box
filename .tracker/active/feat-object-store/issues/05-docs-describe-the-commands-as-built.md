# 05: Docs describe the commands as built

Status: resolved

Blocked by: 02, 03

**What to build:** The "Docs" decisions in `../spec.md`. In the architecture: the "bake" section drops `conformance` from the planned root commands and says leaves are linted and tested through `bake foreach`; `up` and `down` start and stop the core only; "Running end to end" says a stage is named `<number>-<short name>` everywhere, with how `e2e` picks one left to PR 07's grill; "Swappable components" no longer says `bake conformance` runs the tests. In `AGENTS.md` and `CONTRIBUTING.md`, through their bake-managed editable sections: `bake foreach test` runs before a PR and needs Docker.

**Acceptance:**

- [x] No doc mentions `bake conformance` or `bake test-components`.
- [x] Every command a doc presents as existing is in `bake --help` or a leaf's `bake --help`.
- [x] `AGENTS.md`'s "before you open a pull request" line includes `bake foreach test`.
- [x] `bake lint --all-tiers` passes, links included.

## Comments

- 2026-12-13: The "before you open a pull request" line in `AGENTS.md` and the checks lines in `CONTRIBUTING.md` are bake-owned template text, not editable sections. Decision (maintainer): add `bake foreach test` (needs Docker) as a line in `AGENTS.md`'s editable `rules` (or `pointers`) section and in `CONTRIBUTING.md`'s editable `repo` section; leave the managed command line unchanged. The third acceptance item reads as: `AGENTS.md` tells an agent to run `bake foreach test` before opening a PR.
