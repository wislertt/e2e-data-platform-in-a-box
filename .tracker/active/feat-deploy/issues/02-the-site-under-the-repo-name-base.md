# 02: The site under the repo-name base

Status: ready-for-agent

Blocked by: 01

**What to build:** From `../spec.md` ("Site base path"). The root holds the Pages prefix `/e2e-data-platform-in-a-box/` once and passes it to the site leaf as `SITE_BASE_PREFIX` beside `ENV`. The site leaf joins it with its `site_folder` and hands the full base to Astro; the base-path function in the site's TypeScript goes. `bake e2e` builds under the same base locally, so today's `deploy-d` publishes a page whose links resolve on Pages.

**Acceptance:**

- [ ] The e2e test asserts every absolute `href` and `src` on the built page starts with `/e2e-data-platform-in-a-box/d/`.
- [ ] The site leaf builds `p` under the prefix alone and `n` under the prefix plus `n/` (its own tests).
- [ ] The prefix is spelled out once, in the root.
- [ ] Demo: a PR labelled `deploy-d` publishes the page and its favicon loads on Pages.
- [ ] `bake lint`, `bake test` and `bake foreach test` pass.
