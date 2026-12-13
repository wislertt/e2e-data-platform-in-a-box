# `n` replicated and `d` masked from `p`, sources only

## Context

`p`'s data is treated as real, as in a real business: card numbers, names and emails sit in the OLTP. `n` is the milestone candidate and should see production-like data; `d` runs PR code and sits outside the sensitive data boundary. Iceberg metadata holds absolute file paths.

## Decision

On every deploy, `n` gets a faithful unmasked copy of `p` from the replicator, and `d` gets a masked copy from the masker. Only sources are copied: the OLTP history and the `raw` tables. Everything downstream (`stg`, `dim`, `fact`, `mart`, the model) is rebuilt by the environment's own pipelines, which also tests them.

The masker is driven by the data contracts: the fields marked PII decide the method per column. Card numbers get deterministic tokens so joins and fraud features still work, names and emails get seeded fake values, and amounts and timestamps stay real so fraud patterns survive. Sampling keeps whole customers. A boundary test scans `d` for any of `p`'s raw card numbers or emails and fails the run on a hit.

Not built yet: stage 0 and the replicator arrive in P1, the masker in P3. Until then `d` and `n` start from the seed.

## Considered options

- **A file-level copy of `p`'s object store.** Rejected: Iceberg metadata holds absolute paths, so the copy would point `d` at `p`'s buckets. Without file copies, bucket names can carry the env code.
- **Copying downstream tables too.** Rejected: the environment's pipelines would never be tested on the data they run on.
- **Unmasked data in `d`.** Rejected: `d` runs PR code outside the sensitive data boundary.
- **A separate list of columns to mask.** Rejected: masking follows the governance metadata in the contracts, so the two cannot disagree.
