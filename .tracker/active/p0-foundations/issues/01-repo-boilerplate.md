# 01: Repo boilerplate

**What to build:** A public repo, `wislertt/e2e-data-platform-in-a-box`, set up the way my other repos are: `main` plus a `develop` branch cut from it, a root bakebook on bakefile's Python Space, MetaBakebook, base Factory, local markdown tracker Factory, zerv flow Factory and managed workflows, the Steering files and `.tracker/` layout written by the Factories, lint and pre-commit, an empty CI that passes, and a stub README. Boilerplate only: no plan docs, no platform code.

Blocked by: None (can start immediately)

Status: resolved

- [ ] The repo is public on GitHub, with `main` and `develop`; this ticket's PR targets `develop`.
- [ ] bakefile is pinned to 0.0.105 or later.
- [ ] `bake lint` passes locally and in CI; pre-commit runs the same checks.
- [ ] The Factories' managed files (Steering files, tracker docs, triage labels) are present and their checks pass.
- [ ] The custom env set `d`, `n`, `p` exists with one Env Bakebook each; locally `ENV` defaults to `d`.
- [ ] Managed light jobs run on `ubuntu-latest`; nothing image-heavy exists yet.
- [ ] The README stub says what the repo is and points at the roadmap.
