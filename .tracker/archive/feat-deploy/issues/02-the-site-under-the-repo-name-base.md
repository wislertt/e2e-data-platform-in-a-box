# 02: The site under the repo-name base

Status: resolved

Blocked by: 01

**What to build:** From `../spec.md` ("Site base path"). The root holds the Pages prefix `/e2e-data-platform-in-a-box/` once and passes it to the site leaf as `SITE_BASE_PREFIX` beside `ENV`. The site leaf joins it with its `site_folder` and hands the full base to Astro; the base-path function in the site's TypeScript goes. `bake e2e` builds under the same base locally, so today's `deploy-d` publishes a page whose links resolve on Pages.

**Acceptance:**

- [x] The e2e test asserts every absolute `href` and `src` on the built page starts with `/e2e-data-platform-in-a-box/d/`.
- [x] The site leaf builds `p` under the prefix alone and `n` under the prefix plus `n/` (its own tests).
- [x] The prefix is spelled out once, in the root.
- [x] Demo: a PR labelled `deploy-d` publishes the page and its favicon loads on Pages.
- [x] `bake lint`, `bake test` and `bake foreach test` pass.

## Comments

- The Demo item waits for the live run: it needs a push and a PR labelled `deploy-d` deploying to Pages, which this local branch cannot do.
- The site leaf's base tests live in the root's `tests/test_site_leaf.py` beside its env selection tests (the leaf's own `bake test` runs only TypeScript); they drive `bake -C consumer/site -n build` and read the `--base` it hands Astro.
- The root holds the prefix as `site_base_prefix` on `BaseRootBakebook` and sets `SITE_BASE_PREFIX` only when it runs the site leaf. The leaf defaults it to `/`, so the leaf run alone builds under its folder at the host root.
- Demo done on PR #7 ([run 49517362215](https://github.com/wislertt/e2e-data-platform-in-a-box/actions/runs/49517362215)): `/d/` is live and links its favicon as `/e2e-data-platform-in-a-box/d/favicon.svg`.
