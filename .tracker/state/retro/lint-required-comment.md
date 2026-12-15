# A lint-required comment flagged as duplication

- **Coding standards**: the review flagged the `contents: write` comments in `.github/workflows/ci.yml` and `deploy.yml` as duplication, but `jactionlint --profile pedantic` (`undocumented-permissions`) requires a comment on every write permission; `CODING_STANDARDS.md` says nothing about comments a lint step requires.

Seen: 2026-12-15
Missed: 0
