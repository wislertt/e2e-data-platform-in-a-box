# Spec: Deploy (P0 PR 10)

Status: ready-for-agent

Branch: `feat/deploy`, from `develop`. Absorbs the seed `.tracker/backlog/platform-plan/p0/prs/10-deploy.md` (grilled 2026-12-14). Blocked by PR 16 (merged). The GitHub settings task, split out of this PR's seed, is PR 18 and comes after this one. P0 map: `.tracker/backlog/platform-plan/p0/spec.md`. Architecture: `docs/reference/architecture.md` ("Handoff between stages", "Environments and CI", "Branches and deploys", "Secrets", "Workflows"); reasons in ADR 0003 (ephemeral CI platform, state kept only for `p`) and ADR 0004 (staged runs).

## Problem Statement

The walking skeleton deploys only `d`, and only by publishing the page the e2e test job built. There is no `n` or `p`, nothing stops two PRs deploying to the same environment at once, and a push to `main` deploys nothing. In CI the whole chain runs in one job, so nothing yet proves that a stage can start from the volumes another job left behind, which ADR 0004 needs: every later stage is one CI job.

The site also only works at a Pages root. On `wislertt.github.io/e2e-data-platform-in-a-box/` every absolute link misses the repo folder: the walking skeleton's page only loses its favicon, but PR 09's DuckDB-WASM and Plot assets would 404.

The repo is open source and meant to be cloned and played with. Its future secrets must not stand in a cloner's way, yet the owner wants Bitwarden as the one place values live.

## Solution

Every deploy is a staged run of one logical date into one environment, ending in that environment's site on Pages.

- A `deploy-d`, `deploy-n` or `deploy-p` label on a PR deploys that PR's code to the environment and holds its environment lock until the PR closes or loses the label; a PR's `p` deploy also waits for one approval before publishing. A push to `main` deploys `d`, `n` and `p` in parallel.
- In CI each stage is one job; the stopped core's volumes travel to the next job as an Actions artifact, through `bake handoff save` and `bake handoff load`, which work the same locally.
- The site is built under the repo's Pages prefix plus the environment's folder: `p` at the prefix, `d` and `n` under `d/` and `n/`. The prefix is one value in the root, so a custom domain later is a one-line change.
- The root and the leaves that read `ENV` choose their per-environment values through Env Bakebooks on bakelib's landing zone env set.
- `fnox.toml` names every future secret, each optional and pointing at the owner's Bitwarden; a cloner needs none of them and can plug in their own.

## User Stories

Deploying from a PR

1. As the developer, I want a `deploy-d`, `deploy-n` or `deploy-p` label on a PR to deploy that PR's code to the environment, so that I can see my change running in a real environment.
2. As the developer, I want a PR deploy to run only after the e2e test passes, so that code that failed its checks never reaches an environment.
3. As the developer, I want a PR deploy to take the environment lock before its first stage, so that two PRs never deploy to the same environment at once.
4. As the developer, I want the lock held by the PR, not by one CI run, so that a new push redeploys without losing the environment to another PR.
5. As the developer, I want a deploy that finds another PR holding the lock to fail at once and say who holds it, so that I know whom to ask instead of waiting on a silent queue.
6. As the developer, I want closing a PR, or removing its deploy label, to release its lock, so that the environment is free again without manual cleanup.
7. As the developer, I want a `deploy-p` deploy to wait for my approval, so that the public site never changes without me saying so.
8. As the developer, I want every push to a labelled PR to redeploy it, so that the environment shows the PR's latest code.
9. As the developer, I want a new label to take effect on the next push or a rerun of the PR's CI, not by restarting CI on every label change, so that unrelated labels such as `pre-release` never cancel a run.
10. As the developer, I want a superseded PR run to be cancellable at any point of its deploy, so that a quick second push is never blocked by the first.
11. As the developer, I want every deploy step to be safe to interrupt and safe to repeat, so that a cancelled deploy leaves the environment either as it was or as the next run makes it.

Deploying from `main`

12. As the developer, I want a push to `main` to deploy `d`, `n` and `p`, so that every milestone reaches every environment.
13. As the developer, I want the three environments to deploy in parallel from one matrix, with one failing environment not stopping the others, so that a milestone deploy is as fast as one environment.
14. As the developer, I want a `main` deploy that finds an environment locked by a PR to fail that environment at once, so that a milestone never silently cuts off a PR's deploy and never hangs waiting.
15. As the developer, I want to recover a blocked milestone deploy by hand, by removing the PR's label and rerunning the failed job, so that the recovery is a choice I make.
16. As the developer, I want a `main` deploy to release its lock at the end even when it fails, so that a failed milestone never leaves an environment locked.
17. As the developer, I want a `main` deploy never to be cancelled by a later push, so that a milestone deploy always finishes.

Staged run in CI

18. As the developer, I want each stage of a deploy to run as its own CI job, so that each stage gets a whole runner's memory, as ADR 0004 requires.
19. As the developer, I want each stage job to hand the stopped core's volumes to the next job as an artifact, so that stage 5 sees what stage 2 wrote.
20. As the developer, I want the hand-off artifacts kept for one day, so that they do not fill the repo's artifact storage.
21. As the developer, I want each deploy's final state kept as a 7-day artifact, so that I can inspect what a `d` or `n` deploy left behind, as ADR 0003 says.
22. As the developer, I want the logical date a deploy runs computed once, as yesterday in UTC, when the deploy starts, and passed to every stage, so that all stages of one deploy process the same day and no stage reads the clock.
23. As the developer, I want every deploy in this PR to start from the seed, so that deploys need no saved state until PR 11.

Handoff locally

24. As the developer, I want `bake handoff save --to DIR` to stop the core and save its volumes to a folder, so that the copy is consistent and I can carry it to another job or machine.
25. As the developer, I want `bake handoff load --from DIR` to restore saved volumes into a stopped core, so that the next `bake e2e <stage>` starts from them.
26. As the developer, I want the handoff to take every volume of the core's Compose project, so that Polaris's Postgres joins it in PR 05 without a change to the handoff.
27. As the developer, I want `bake handoff load` to refuse to overwrite volumes while the core is running, so that a restore never corrupts a live store.

Site and base path

28. As a site visitor, I want `p` at `wislertt.github.io/e2e-data-platform-in-a-box/` and `d` and `n` under its `d/` and `n/`, so that I can see each environment's state.
29. As a site visitor, I want every link and asset on each environment's page to resolve under that environment's folder, so that nothing 404s, including the assets PR 09 adds.
30. As the developer, I want the repo's Pages prefix to be one value in the root, passed to the site leaf, so that moving to a custom domain later changes one line.
31. As the developer, I want `bake e2e` to build under the same prefix locally, so that the e2e test checks the same links Pages serves.
32. As the developer, I want publishing `p` to replace only the root of `gh-pages` and keep `d/` and `n/`, and publishing `d` or `n` to keep the root, so that each deploy touches only its own environment.
33. As the developer, I want `gh-pages` to stay one orphan commit, so that the branch never grows a history of built sites.

Environments in bake

34. As the developer, I want the root, the site leaf and the object store leaf each to have one Env Bakebook per environment, grouped and chosen by `ENV`, so that per-environment values are fields, not `if env == …` branches.
35. As the developer, I want an unset `ENV` to run as `d`, so that local work needs no setup.
36. As the developer, I want an `ENV` outside `d`, `n` and `p` refused when the bakebook loads, naming the three, so that a typo never runs against a made-up environment.
37. As the developer, I want each leaf to keep its own Env Bakebook group, so that a leaf still moves to its own repo unchanged.
38. As the developer, I want P1's per-environment values (scale, the refresh kind) to have an obvious place to go, so that stage 0 adds fields, not branches.

Secrets

39. As a person who just cloned the repo, I want to run `bake up`, `bake e2e` and the tests with no secret and no Bitwarden setup, so that I can play with the platform at once.
40. As the developer, I want every secret the repo will ever need named in `fnox.toml` with its purpose, so that the list is complete before any job reads one.
41. As the developer, I want every listed secret optional, so that a missing value never fails a run that does not need it.
42. As the developer, I want `fnox.toml` to point at my Bitwarden, so that Bitwarden stays the one place my values live and GitHub only ever holds a seed secret.
43. As a person who cloned the repo, I want to supply a value by exporting its env var or by pointing the same name at my own vault in a gitignored `fnox.local.toml`, so that I can plug in my own keys without editing tracked files.
44. As the developer, I want the code to read secrets only as plain env vars, so that nothing outside the secrets list knows about fnox or Bitwarden.

Docs

45. As an agent working in the repo, I want the architecture doc to describe deploys, the handoff, the base path, Env Bakebooks and secrets as built, so that I do not plan against the old design.
46. As an agent, I want the architecture doc to say the same thing everywhere about label events, so that I do not add a `labeled` trigger by mistake.

## Implementation Decisions

Environments and Env Bakebooks

- The environment set is bakelib's `GcpLandingZoneEnv` preset, used as is; it ranks `d` lowest, so an unset `ENV` falls back to `d`. A group defining only `d`, `n` and `p` refuses the preset's other codes at load. No custom env class.
- The root, the site leaf and the object store leaf take the shape of run-abc's service leaves: a `Base…` bakebook with everything shared, `…D`, `…N` and `…P` subclasses that differ only in their env and per-environment fields, grouped in `EnvBakebooks[Base…]` with attributes `d`, `n` and `p`, and the module's `bakebook` chosen with `Group.get()`.
- Per-environment fields in this PR: `site_folder` (`d`, `n`, or empty for `p`) on the root and the site leaf. The object store leaf has none yet; its env only feeds bucket names.
- Naming functions such as `bucket_name` keep their own env literal as a plain parameter type.
- A leaf that does not read `ENV` (the batch ingestion leaf) is unchanged.

Site base path

- The full base is the Pages prefix plus the environment's folder: `/e2e-data-platform-in-a-box/` for `p`, `/e2e-data-platform-in-a-box/d/` and `/e2e-data-platform-in-a-box/n/` for `d` and `n`.
- The prefix is one value in the root bakebook. The root passes it to the site leaf as `SITE_BASE_PREFIX` beside `ENV`; the site leaf joins it with its own `site_folder` and hands the full base to Astro. The base-path function in the site's TypeScript goes.
- No custom domain. Pages allows one custom domain per repo, so one domain with a folder per environment, never a subdomain per environment; a custom domain later sets the prefix to `/`.

Publishing

- `publish-site` publishes to the active environment's `site_folder`. It stops refusing `p`: for `p` it replaces the root of `gh-pages` and keeps `d/`, `n/` and `.nojekyll`; for `d` and `n` it keeps the root.
- `gh-pages` stays one orphan commit, force-pushed with a lease and retried up to 3 times when another deploy got in between, as the walking skeleton built it.

Handoff between stages

- `bake handoff save --to DIR` stops the core (services are always stopped before their files are copied), then writes one archive per volume of the core's Compose project into `DIR`.
- `bake handoff load --from DIR` refuses while the core is running, then replaces the core's volumes with the archives in `DIR`. The next `bake e2e <stage>` starts the core on top of them.
- Both are commands of the root bakebook; they reach Docker volumes through the Compose project, not through any one component's product API.
- Locally nothing changes for `bake e2e` without a stage: the core stays up and the volumes stay on disk.

Workflows

- The e2e test job stays one job (`tests/e2e`: two days plus a rerun) and gates every PR deploy. It no longer uploads a site for publishing.
- `deploy-env.yml` (`workflow_call` only) deploys one environment, with inputs for the environment, the logical date and the lock owner. Its jobs, in order:
    1. take the environment lock through zerv's shared lock workflow, with the wait timeout 0 (fail at once when another owner holds it);
    2. one job per stage on `ubuntu-24.04-arm`: download the previous stage's handoff artifact (none for the first stage), `bake handoff load`, `bake e2e <stage> --logical-date D`, `bake handoff save`, upload `state-<env>-<stage>` with 1-day retention;
    3. the last stage also builds the site and uploads `state-<env>-final` with 7-day retention;
    4. publish the site with `bake publish-site`;
    5. for a `main` deploy only, release the lock in a job that runs whatever happened before it. A PR's lock is released by `pr-unlock.yml`.
- The stage jobs and the publish job run in the GitHub Environment named after the environment, which has no reviewer. A PR's `p` deploy waits once, in an `approve` job before publish, for a reviewer of the `p-approval` Environment; a `main` deploy of `p` does not wait (revised after the first live run, which asked for three approvals).
- Lock owners: a PR deploy owns the lock as `refs/pull/<number>/merge`, as zerv's `shared-pr-unlock.yml` expects; a `main` deploy owns it as the commit SHA.
- `ci.yml` (managed by bakefile, extended in its "additional jobs" section): one job per label (`deploy-d`, `deploy-n`, `deploy-p`) calls `deploy-env.yml` when the PR carries that label, after `e2e` and the label check pass. No `always()`, `failure()` or `cancelled()` in their conditions. `ci.yml` keeps `cancel-in-progress: true` and gains no `labeled` trigger.
- `cd.yml` (managed, "additional jobs"): one matrix job over `d`, `n` and `p` with `fail-fast: false` calls `deploy-env.yml`. `cd.yml` keeps `cancel-in-progress: false`.
- The logical date is computed once, as yesterday in UTC, by a small job at the start of each caller, and passed to every stage as input. It is the one wall-clock read of a deploy, like `_loaded_at` in a run.
- `pr-unlock.yml` triggers on `pull_request` `closed` and `unlabeled` and calls zerv's `shared-pr-unlock.yml` for `["d", "n", "p"]` with prefix `deploy-`. It is the third workflow, after `semantic-pull-request.yml` and `security.yml`, allowed its own trigger.
- Every deploy step is safe to interrupt and safe to repeat: the lock is owned by the PR, publishing is one leased push, artifacts are written whole. PR 11's state push follows the same rule (upload the new asset before pruning old ones).
- Jobs with `contents: write`: the lock and unlock jobs (lock branches) and the publish job (`gh-pages`), plus bakefile's managed versioning jobs. No other job writes.
- zerv shared workflows are pinned by SHA to the same release `ci.yml` already uses.

Secrets

- One committed `fnox.toml` at the root lists every future secret. Two providers point at the owner's Bitwarden: `bw-ci` (project `ci`) and one for the `p` Environment's own project. A Bitwarden project ID is an identifier, useless without a token.
- Its secrets, each with a `description` and `if_missing = "ignore"`:
    - `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` (`sc-p-dockerhub-wislertt-token`, `bw-ci`): an optional Docker Hub login for the image mirror, only if anonymous pulls are ever rate-limited;
    - `ANTHROPIC_API_KEY` (`p`'s project): the Claude baseline of P4's Text-to-SQL eval, run only by manual dispatch in the `p-approval` Environment, behind its approval.
- `fnox.local.toml` is gitignored, added through the root bakebook's gitignore override, since `.gitignore` is managed.
- No job reads a secret in this PR, so no `FnoxSpace`, no bakefile bump from 0.0.105, and no GitHub secret is set. GitHub will only ever hold seed secrets (`FNOX_BWS_ACCESS_TOKEN` as a repo secret for `ci`, and as a `p` Environment secret for `p`'s project), set when a job first reads a secret.
- Code reads secrets only as plain env vars.

Docs

- `docs/reference/architecture.md`:
    - describes deploys, the handoff commands, the base path, Env Bakebooks and secrets as built;
    - fixes the "Workflows" claim that adding a label restarts CI (the managed `ci.yml` has no `labeled` trigger);
    - replaces "Custom `BaseEnv` with `("d", "n", "p")`" with the landing zone env set and the run-abc shape;
    - replaces the secrets list as "the seam for the bakefile backlog item" with `fnox.toml` and bakefile's shipped Bitwarden support;
    - says "environment lock" for the claim (the glossary term), keeping zerv's own names where it names zerv's workflows.
- The P0 map (`.tracker/backlog/platform-plan/p0/spec.md`) already has row 18, after row 10.

## Testing Decisions

- A good test drives behaviour from the outside, through the same `bake` command or the same workflow file a developer or CI uses, and asserts what a user can observe: the built page and its links, the `gh-pages` tree, a command's exit code and message, the wiring of a workflow. It never asserts on private helpers or on how a volume archive is laid out inside.
- Seam 1, the staged run (`tests/e2e/test_chain.py`, the main acceptance test). It keeps the two logical dates and the rerun, and adds:
    - the handoff CI performs, run locally: `2-batch`, `bake handoff save`, `bake down --volumes`, `bake handoff load`, `5-site`; the page shows the same row count and last logical date as the unbroken chain;
    - every absolute `href` and `src` on the built page starts with the environment's full base, `/e2e-data-platform-in-a-box/d/`.
- Seam 2, workflow wiring (`tests/test_workflows.py`): `deploy-env.yml` has one job per stage and chains `state-<env>-<stage>` artifacts with 1-day retention and a 7-day final; the lock is taken before the first stage with no wait, and released for `main` in a job that always runs; PR deploys call it per label after `e2e` with no status functions in the condition; `cd.yml` runs one `d`/`n`/`p` matrix with `fail-fast: false`; stage and publish jobs use the env's GitHub Environment; the logical date comes from one job and reaches every stage; `pr-unlock.yml` is the one more workflow with its own trigger; `ci.yml` still has no `labeled` trigger; the set of `contents: write` jobs is exactly the lock, unlock and publish jobs plus the managed ones; every `fnox.toml` secret has `if_missing = "ignore"` and a description.
- Seam 3, the Pages publisher (`bakelib_next/tests/test_pages.py`): publishing to the root replaces it and keeps `d/`, `n/` and `.nojekyll`; publishing to `d/` keeps the root; one orphan commit either way.
- Seam 4, environment selection through `bake` (in the style of `tests/test_e2e.py`, and each leaf's own tests): `ENV` unset runs as `d`; `ENV=x` is refused at load and names `d`, `n` and `p`; `publish-site` publishes to the root only for `p`; the site leaf builds under `SITE_BASE_PREFIX` plus its folder.
- Not tested here: the environment lock's own behaviour (zerv's tests cover it; seam 2 checks the call), and GitHub's approval gate.
- Prior art: `tests/e2e/test_chain.py` and its page parser, `tests/test_workflows.py`'s `called` and `contents_writers` helpers, `bakelib_next/tests/test_pages.py`'s bare-remote fixtures.

## Out of Scope

- The GitHub settings task (labels, rulesets, Pages mode, environments, the approval on `p`, squash-only merges): PR 18, after this PR. Until then the settings this PR needs are made by hand.
- State across days: the `state` release, `bake state` and `p` resuming from yesterday (PR 11). Until then every environment starts from the seed.
- The daily schedule and a dispatch input for the logical date (PR 15).
- The image mirror, Renovate and the archived-repo check (PR 12).
- Reading any secret, `FnoxSpace`, setting seed secrets in GitHub.
- A custom domain for Pages.
- A promotion gate from `n` to `p` (with the `stg`/`dim`/`fact` comparison, P3).
- Removing `deploy-p` (once things settle).
- Polaris's Postgres in the handoff: it joins on its own when PR 05 adds it to the core's Compose project.

## Further Notes

- Docker Hub: anonymous pulls are limited to 100 per 6 hours per IPv4 address ([Docker docs](https://docs.docker.com/docker-hub/usage/pulls/)). A push to `main` makes about 12 pulls, mostly from different runner IPs. Reports that GitHub-hosted runners are exempt are not backed by Docker or GitHub, and one reports a 429 on a hosted runner. No token in P0; if a pull fails with 429, the optional Docker Hub login is the fallback, and PR 12 may move earlier.
- fnox, checked on 2026-12-14 with fnox 1.52.0 and a Bitwarden provider but no token: with `if_missing = "ignore"`, a run with nothing set passes with the var unset; an exported env var reaches the command; a `fnox.local.toml` value wins. Not checked, for the first ticket that reads a secret: which wins when a token and an env var are both set, and whether fnox treats an empty string (what GitHub passes for an unset secret) as missing.
- The walking skeleton's `deploy.yml` (publishing `site-d` from the e2e job) is replaced by `deploy-env.yml`.
- Made by hand before the ticket that first deploys `n` or `p`, as the walking skeleton made `deploy-d` and the Pages mode: the `deploy-n` and `deploy-p` labels, and the `n` and `p` GitHub Environments with the owner as required reviewer on `p`. PR 18's settings task later declares the same, and its first run must change nothing of them.
