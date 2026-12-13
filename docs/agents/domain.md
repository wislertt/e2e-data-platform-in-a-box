<!-- managed by bakefile; run `bake mc view <path>` to see what you may edit -->

# Domain Docs

How the engineering skills should consume this repo's domain documentation when exploring the codebase.

## Before exploring, read these

- **`GLOSSARY.md`** at the repo root.
- **`docs/adr/`**: read ADRs that touch the area you're about to work in.

If a glossary doesn't exist, or `docs/adr/` holds no ADR yet, **proceed silently**. Don't flag the absence; don't suggest writing one upfront. The `/domain-modeling` skill (reached via `/grill-with-docs` and `/improve-codebase-architecture`) writes a glossary or an ADR when terms or decisions actually get resolved. `docs/adr/` always exists: bake keeps it with a `.gitkeep`.

## File structure

`GLOSSARY.md` at the root holds this repo's terms. New terms go in it.

```
/
├── GLOSSARY.md                          ← this repo's own terms
├── docs/adr/
│   ├── 0001-event-sourced-orders.md
│   └── 0002-postgres-for-write-model.md
└── src/
```

## Use the glossary's vocabulary

When your output names a domain concept (in an issue title, a refactor proposal, a hypothesis, a test name), use the term as defined in `GLOSSARY.md`. Don't drift to synonyms it explicitly avoids.

If the concept you need isn't in it yet, that's a signal: either you're inventing language the project doesn't use (reconsider) or there's a real gap (note it for `/domain-modeling`, which adds it to `GLOSSARY.md`).

## Flag ADR conflicts

If your output contradicts an existing ADR, surface it explicitly rather than silently overriding:

> _Contradicts ADR-0007 (event-sourced orders), but worth reopening because…_
