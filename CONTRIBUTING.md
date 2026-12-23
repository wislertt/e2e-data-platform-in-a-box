<!-- managed by bakefile; run `bake mc view <path>` to see what you may edit -->

# Contributing

## Read first

- Read `CODING_STANDARDS.md` before writing code or reviewing a diff.
- Read `docs/agents/steering.md` before editing a Steering file or reviewing a diff to one.
- Read `docs/agents/pstack/comment-sicko.md` and `docs/agents/pstack/unslop.md` before reviewing a diff.
- Read `GLOSSARY.md` before naming something new.
- Read `docs/adr/` before changing a decision already made.

## Setup and checks

- Install the `bake` CLI once, globally: `uv tool install "bakefile[locked]"` or `mise use -g 'pipx:bakefile[extras=locked]'`.
- Set up the repo: `bake setup-dev`.
- Quick automated checks (before you commit): `bake lint`.
- Automated checks (before you open a pull request): `bake lint --all-tiers`, then `bake test`.
- Update tools and dependencies: `bake update`.
- Every other command: `bake --help`.

## Workflow

- Releases are cut from the `main` branch.
- CI runs these checks on a pull request: `test`, `lint`.
- CI gives each pull request a version with zerv.
- A push to `main` runs CD: semantic-release cuts the next `vX.Y.Z` tag and a GitHub release when one is due.

## Tickets

Work is tracked as markdown files under `.tracker/`, committed to git. Read `docs/agents/issue-tracker.md` before reading or writing a spec or ticket.

## More to read

- `README.md`: what the platform is.
- `docs/reference/architecture.md`: how the platform is built, and which phase or PR builds each part.
- `docs/adr/`: the decisions that are hard to reverse, with their reasons.
- `GLOSSARY.md`: the domain terms.
- `AGENTS.md` › Rules: the repo's rules, including the leaf tests to run before a pull request.
- `tests/e2e/`: the e2e test, which `bake test` skips. With Docker running, run it with `uv run pytest tests/e2e`. It runs `bake e2e` for two logical dates and a rerun in a Compose project of its own, and leaves the built page in `consumer/site/build/<compose project>/`.
