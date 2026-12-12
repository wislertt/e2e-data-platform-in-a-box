# 02: Plan split into repo docs

**What to build:** The agreed plan (the wiki's `plan.md`) becomes the repo's own docs, so specs and tickets point at repo files: README (pitch, architecture diagram placeholder, "why this language here"), the architecture reference, ADRs 0001 to 0007, the glossary (domain terms only) and the roadmap notes (phases, exit criteria, stretch, facts to check). The P0 spec and these tickets move into `.tracker/active/p0-foundations/`.

Blocked by: 01

Status: resolved

- [ ] ADRs 0001 to 0007 exist, each with context, decision and the alternatives rejected, matching the plan's "Where this plan goes" list.
- [ ] The glossary holds the domain terms listed in the plan and no implementation details.
- [ ] The spec and all 14 tickets live under `.tracker/active/p0-foundations/`, and the wiki copies are replaced by a pointer.
- [ ] The wiki's project note links to the repo docs; the wiki index entry is updated.
- [ ] Markdown and link checks pass.
