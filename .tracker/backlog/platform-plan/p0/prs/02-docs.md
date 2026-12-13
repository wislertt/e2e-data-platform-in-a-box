# 02: Docs

Status: needs-triage

Blocked by: 01

**Goal:** The plan readable as the repo's own docs, so later specs point at repo docs instead of this backlog.

**Demo:** A reader opens the README, follows it to the architecture, the ADRs and the roadmap, and finds every P0 decision.

**Includes** (ported from `p0-foundations`, trimmed to what exists after PR 01):

- README pitch, a short list of phases linking to the roadmap, and the "why this language here" table.
- `docs/reference/architecture.md`; sections on parts not built yet stay as the plan, marked as planned.
- ADRs 0001 to 0008 in `docs/adr/`, with the site tool research at `docs/research/site-tool.md`, linked from ADR 0008.
- `GLOSSARY.md`, domain terms only.
- Steering pointers to the new docs.
- `../../notes.md` trimmed to phases, exit criteria, stretch, facts to check and open questions, so it is the one roadmap. No `docs/reference/roadmap.md`.

**Leaves out:** any code, image or workflow.

**Acceptance:**

- [ ] ADRs 0001 to 0008 exist, each with context, decision and the alternatives rejected.
- [ ] The site tool research is ported and ADR 0008 links to it.
- [ ] The glossary holds the domain terms and no implementation details.
- [ ] `AGENTS.md` points at the architecture before a component, stage, bucket, table, topic or CI job change, and its rules name the data prefixes.
- [ ] No doc describes a file, command or workflow as existing before its PR lands.
- [ ] Markdown and link checks pass.

**Settled in grilling (2026-12-13):** one PR, one ticket, branch `docs/platform-docs`, spec at `.tracker/active/docs-platform-docs/`.
