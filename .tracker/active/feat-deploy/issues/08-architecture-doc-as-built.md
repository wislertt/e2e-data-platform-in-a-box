# 08: Architecture doc as built

Status: resolved

Blocked by: 07

**What to build:** From `../spec.md` ("Docs"). `docs/reference/architecture.md` describes deploys, the handoff commands, the base path, Env Bakebooks and secrets as built, and its opening paragraph names PR 10's part.

**Acceptance:**

- [x] "Workflows" no longer says adding a label restarts CI; every mention of label events agrees with the managed `ci.yml`.
- [x] "Custom `BaseEnv` with `("d", "n", "p")`" is replaced by the landing zone env set and the run-abc shape.
- [x] "Secrets" describes `fnox.toml`, optional secrets, `fnox.local.toml` and bakefile's shipped Bitwarden support, not a backlog item.
- [x] The base path and the Site column of the environments table name the repo-name prefix.
- [x] Prose says "environment lock" for the claim, keeping zerv's names where it names zerv's workflows.
- [x] "Handoff between stages" names `bake handoff save` and `bake handoff load`.
- [x] `bake lint` passes, including the offline link check.
