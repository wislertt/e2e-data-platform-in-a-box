# 08: Stage 5 stub and a local two-day run

**What to build:** The site stage as a stub and the first end-to-end chain: stage 5 exports `raw.hello` as `exp` data and builds an Evidence page showing the row count and the last business day. `bake e2e` runs stage 2 then stage 5 for a business day, locally, and two consecutive business days show the page going from 1 row to 2.

Blocked by: 07

Status: ready-for-agent

- [ ] The export follows the `<prefix>__<name>` rule outside the catalog.
- [ ] `bake e2e` runs the stages in order, each starting and stopping its own profile.
- [ ] Two runs for consecutive business days show row count 1, then 2, and the right last business day on the built page.
- [ ] A run with no state rebuilds from the seed.
- [ ] This is the local form of the main acceptance test (the staged run seam).
