# 05: The secrets list

Status: resolved

Blocked by: None (can start immediately)

**What to build:** From `../spec.md` ("Secrets"). A committed `fnox.toml` names every future secret, each optional (`if_missing = "ignore"`) with a description, through two providers pointing at the owner's Bitwarden (`bw-ci` for project `ci`, one for the `p` Environment's project): `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` (optional mirror login), `ANTHROPIC_API_KEY` (P4's Claude baseline, manual dispatch in `p`). `fnox.local.toml` is gitignored through the root bakebook's gitignore override. No job reads a secret, no `FnoxSpace`, no bakefile bump, no GitHub secret.

**Acceptance:**

- [x] A test reads `fnox.toml` and asserts every secret has `if_missing = "ignore"` and a description.
- [x] `fnox.local.toml` is ignored by git, and the managed `.gitignore` still regenerates cleanly.
- [x] No code outside `fnox.toml` names fnox or Bitwarden; code reads secrets only as env vars.
- [x] `bake lint`, `bake test` and `bake foreach test` pass, with no token set.

## Comments

- `fnox.local.toml` was already ignored by bakefile's own `*.local.toml` line in the managed `.gitignore`, so no gitignore override was added to `bakefile.py`.
- The two Bitwarden `project_id` values are placeholders (all zeros, each under a `TODO`): the owner's `ci` and `p` project IDs were not findable. Fill them in before PR 10 merges.
