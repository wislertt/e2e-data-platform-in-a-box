# 08: Architecture doc as built

Status: ready-for-agent

Blocked by: 07

**What to build:** From `../spec.md` ("Docs"). `docs/reference/architecture.md` describes deploys, the handoff commands, the base path, Env Bakebooks and secrets as built, and its opening paragraph names PR 10's part.

**Acceptance:**

- [ ] "Workflows" no longer says adding a label restarts CI; every mention of label events agrees with the managed `ci.yml`.
- [ ] "Custom `BaseEnv` with `("d", "n", "p")`" is replaced by the landing zone env set and the run-abc shape.
- [ ] "Secrets" describes `fnox.toml`, optional secrets, `fnox.local.toml` and bakefile's shipped Bitwarden support, not a backlog item.
- [ ] The base path and the Site column of the environments table name the repo-name prefix.
- [ ] Prose says "environment lock" for the claim, keeping zerv's names where it names zerv's workflows.
- [ ] "Handoff between stages" names `bake handoff save` and `bake handoff load`.
- [ ] `bake lint` passes, including the offline link check.
