# 01: Platform docs

Status: ready-for-agent

Blocked by: None (can start immediately)

**What to build:** Everything in `../spec.md`: README, architecture, ADRs 0001 to 0008 with the site research, the two-section glossary, the business day to logical date rename, steering pointers, the trimmed roadmap and an offline link check in `bake lint`.

**Acceptance:**

- [ ] ADRs 0001 to 0008 exist, each with context, decision and the alternatives rejected; ADR 0008 links the site research and ADR 0002 links the roadmap's open questions.
- [ ] The architecture opens with what exists, names the phase or PR for each section, and holds the FX and Airflow mapping decisions.
- [ ] The glossary has Data engineering and In the box sections with the terms in the spec, and no implementation details.
- [ ] "Business day" as the run's input day no longer appears; logical date replaces it in steering, the roadmap, the P0 spec and the P0 seeds.
- [ ] `AGENTS.md` points at the architecture before a component, stage, bucket, table, topic or CI job change, and its rules name the data prefixes.
- [ ] `notes.md` holds only the roadmap sections in the spec, with first-pass findings marked for reconfirmation and the P1 Airflow check.
- [ ] No doc describes a file, command or workflow as existing before its PR lands.
- [ ] `bake lint --all-tiers` passes with the link check, and the check fails on a deliberately broken link.
- [ ] `bake test` passes.
