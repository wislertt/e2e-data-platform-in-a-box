# 05: The secrets list

Status: ready-for-agent

Blocked by: None (can start immediately)

**What to build:** From `../spec.md` ("Secrets"). A committed `fnox.toml` names every future secret, each optional (`if_missing = "ignore"`) with a description, through two providers pointing at the owner's Bitwarden (`bw-ci` for project `ci`, one for the `p` Environment's project): `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` (optional mirror login), `ANTHROPIC_API_KEY` (P4's Claude baseline, manual dispatch in `p`). `fnox.local.toml` is gitignored through the root bakebook's gitignore override. No job reads a secret, no `FnoxSpace`, no bakefile bump, no GitHub secret.

**Acceptance:**

- [ ] A test reads `fnox.toml` and asserts every secret has `if_missing = "ignore"` and a description.
- [ ] `fnox.local.toml` is ignored by git, and the managed `.gitignore` still regenerates cleanly.
- [ ] No code outside `fnox.toml` names fnox or Bitwarden; code reads secrets only as env vars.
- [ ] `bake lint`, `bake test` and `bake foreach test` pass, with no token set.
