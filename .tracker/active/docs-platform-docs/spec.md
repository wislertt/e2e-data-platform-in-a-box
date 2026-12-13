# Spec: Platform docs (P0 PR 02)

Status: ready-for-agent

Branch: `docs/platform-docs`, from `develop`. Absorbs the seed `.tracker/backlog/platform-plan/p0/prs/02-docs.md` (grilled 2026-12-13). P0 map: `.tracker/backlog/platform-plan/p0/spec.md`.

## Problem Statement

The plan for the platform lives in one long backlog file, `.tracker/backlog/platform-plan/notes.md`. The repo's own docs are a three-line README and an empty glossary. Every later P0 spec has to point at the backlog file for its decisions and their reasons, and an agent has no architecture to read before it touches a component, and no domain words to name things with.

The first pass on `p0-foundations` already split the plan into repo docs, but those docs describe code that does not exist on `develop`, disagree with the replanned P0 in places, and use "business day" for what the industry calls something else.

## Solution

One docs-only PR turns the plan into the repo's own docs: a README that pitches the platform and links onward, an architecture reference that marks what is planned and which PR builds it, ADRs 0001 to 0008 with the site tool research, and a glossary split into data engineering terms and terms that exist only because the platform runs in a box. `notes.md` is trimmed to the one roadmap. The term "business day" becomes **logical date** everywhere, and an offline link check keeps the links between the docs working from now on.

## User Stories

Reader

1. As a visitor, I want the README to pitch the platform in a paragraph, so that I know what it is before I read further.
2. As a visitor, I want a "How it fits together" section (generation, producer, consumer, undercurrents, staged runs, `d`, `n` and `p`), so that I see the shape without reading the architecture.
3. As a visitor, I want a short list of phases in the README linking to the roadmap, so that I see where the project is going.
4. As a visitor, I want the "why this language here" table, so that each language choice has a reason.
5. As a visitor, I want the README to link the architecture, the ADRs, the glossary and the licence, so that I can follow any thread from the front page.
6. As a visitor, I want the README to send me to `CONTRIBUTING.md` for commands, so that it never lists commands that do not exist yet.
7. As a reader, I want the README, then the architecture, ADRs and roadmap, to hold every P0 decision, so that I never need the backlog to understand P0.

Architecture

8. As a reader, I want one line at the top of the architecture saying only the repo skeleton exists, so that I do not mistake the design for what is built.
9. As a reader, I want each architecture section to name the phase or P0 PR that builds it, so that I know when each part arrives.
10. As a reader, I want planned `bake` command names kept as design vocabulary, so that the architecture and the P0 seeds use the same names.
11. As a reader, I want no path to code that does not exist, so that no doc points at a missing file.
12. As a reader, I want the planned folder layout kept and marked planned, so that I see where each part will live.
13. As a reader, I want the `d`, `n` and `p` codes and their roles in the architecture, so that the glossary stays free of this repo's settings.
14. As a reader, I want the decisions made only on `p0-foundations` (date and time column rules, each leaf folder as one repo, fixtures as release assets with a committed manifest, Renovate holding minor and major bumps, `gh-pages` as one orphan commit, the Triggers table) kept as planned design, so that the first pass's decisions are not lost.
15. As a reader, I want the replanned spec and notes to win where the first pass disagrees, so that the docs match the P0 being built: each PR pins only its own images, the compat run is weekly and on PRs that touch the platform, and the first pass's memory figures are gone.
16. As a reader, I want the planned FX conversion written down (latest ECB rate on or before the logical date, the rate's date stored beside the amount, reporting only, no restatement), so that P1 does not reopen it.
17. As a reader, I want the planned Airflow mapping written down (the DAG uses a daily-interval timetable and passes its `data_interval_start` date as the logical date), so that P1 does not ship an off-by-one day.

ADRs

18. As a reader, I want ADRs 0001 to 0008, each with context, decision and the alternatives rejected, so that I know why each hard-to-reverse choice was made.
19. As a reader, I want an ADR to say "no reason beyond the pick was recorded" where none was, so that no reason is invented after the fact.
20. As a reader, I want ADR 0008 to say the plan first picked classic Evidence, so that it does not claim P0 on `develop` ran it.
21. As a reader, I want ADR 0008 to link the site tool research, so that the evidence sits one click from the decision.
22. As a reader, I want ADR 0002's roadmap link to reach the open questions in `notes.md`, so that it does not point at a roadmap file that does not exist.

Glossary

23. As an agent, I want one `GLOSSARY.md` with a **Data engineering** section and an **In the box** section, so that I can tell a word a real payments business uses from one this repo needs only because it is boxed.
24. As an agent, I want each In the box term to name the real-world practice it stands in for where there is one, so that I can translate it for a real business.
25. As an agent, I want **logical date** defined as the UTC calendar day of data a run processes, given as input, never the wall clock, with a note that under a bare daily trigger Airflow's `logical_date` is the run day, not the day of data, so that I use the term without the Airflow mix-up.
26. As an agent, I want **business day** kept with its industry meaning (a working day on a named calendar, such as a TARGET day), so that ECB rate days are named correctly.
27. As an agent, I want **environment refresh** as the parent of replicator and masker, so that I have one word for copying production's source data into a lower environment.
28. As an agent, I want the glossary to say SSOT is `stg`, `fact` and `dim`, with `raw` the landed source and `mart` derived, so that I never treat `raw` or `mart` as SSOT.
29. As an agent, I want the glossary free of tools and implementation, so that it stays a list of words and their meanings.

Rename

30. As an agent, I want "business day" renamed to logical date across the steering files, the roadmap, the P0 spec and the P0 seeds (`_business_date` to `_logical_date`, `--business-day` to `--logical-date`), so that the tracker uses one word for one idea.

Steering

31. As an agent, I want `AGENTS.md` to tell me to read the architecture before adding or changing a component, stage, bucket, table, topic or CI job, so that I know the design before I change it.
32. As an agent, I want an `AGENTS.md` rule that names the data prefixes inline (`raw`, `int`, `stg`, `fact`, `dim`, `mart`, and `log` or `exp` outside the catalog), so that I name every bucket, namespace, table and export correctly without opening another file.
33. As an agent, I want the P0 spec pointer kept in `AGENTS.md`, so that I still find it when writing a P0 spec.
34. As an agent, I want `docs/agents/steering.md` and `CONTRIBUTING.md` to list the architecture and the glossary, so that every route to the docs is current.

Roadmap

35. As the developer, I want `notes.md` trimmed to status, a short intro pointing at the repo docs, phases with cut lines (P0 condensed to a pointer at the P0 spec), history rewrite, stretch, facts to check and open questions, so that it is the one roadmap.
36. As the developer, I want the P0 facts the first pass answered recorded as "first pass found X; reconfirm in PR NN", so that later PRs know what to expect without trusting it blindly.
37. As the developer, I want a P1 check that a DAG run triggered at 00:00 on 14 December processes logical date 13 December, so that the Airflow mapping is tested when Airflow arrives.

Checks

38. As the developer, I want an offline link check in `bake lint`, so that a broken relative link or anchor between the docs fails lint in this and every later PR.
39. As the developer, I want every path and command a doc mentions checked against what exists, so that no doc describes something before its PR lands.

## Implementation Decisions

- Port from `p0-foundations` rather than rewrite: its architecture is the base, its README, ADRs, glossary and site research are the starting text. Where it disagrees with the replanned notes or P0 spec, the notes and spec win.
- The first pass's separate roadmap file is not ported; `notes.md` in the backlog is the one roadmap, and docs link to it there.
- The site tool research moves to the repo's docs as research beside the ADRs and is linked from ADR 0008.
- Glossary: one file, no glossary map (bake writes a map only beside a Shared glossary). Two top-level sections, each keeping topic subheadings where they apply:
    - **Data engineering**: generation, producer, consumer, undercurrent, data product, business day, logical date, payment, refund, settlement, card, merchant, fraud rule, fraud score, external feed, degraded source, dead letter, quarantined day, sensitive data boundary, environment, environment refresh (kinds: replicator, masker; avoid: test data management), stress run, data prefix, single source of truth.
    - **In the box**: fraud label (the simulator's mark; in real life it comes from chargebacks and investigations), scenario, scenario calendar, stage, seed.
- `AGENTS.md`, `CONTRIBUTING.md` and the steering docs are bake-managed: change their editable parts through `bake mc`, so `bake.lock` stays in step.
- Rename scope: every mention of "business day" as the run's input day, in steering, the roadmap, the P0 spec and the P0 seeds for PRs 07, 09, 11 and 15. "Business day" stays only with its industry meaning.
- The link check is tool configuration only: an offline checker of relative links and anchors in every Markdown file, pinned like the other tools, run as a `bake lint` check. No network, so it never flakes on an external site. No other code, image or workflow.
- ADR wording: keep "no reason beyond the pick was recorded" where that is true; do not supply reasons.

## Testing Decisions

- A good check runs the same command a developer runs and fails on something a reader would hit: a broken link, a misplaced glossary, an unformatted file. It never asserts on wording.
- Seam: `bake lint --all-tiers`, extended with the offline link check. It covers Markdown formatting, the steering and glossary checks, and every relative link and anchor. Show it catches a break once by pointing a link at a missing file locally.
- The Automated review covers what lint cannot: every path a doc presents as existing is in the tree, every `bake` command it presents as existing is in `bake --help`, the glossary holds no tool or implementation detail, and each ADR has context, decision and rejected alternatives. It records the result in its debrief.
- `bake test` still passes; nothing new is tested there.

## Out of Scope

- Any platform code, image, Compose file or workflow.
- Object store options and migration debt in the README (PRs 03, 06 and 13).
- An architecture diagram.
- A company name for the payments business.
- Reasons for ADR alternatives that were never recorded.
- Renaming anything on `p0-foundations` (kept as the reference).

## Further Notes

- ECB reference rates are "for information purposes only" (ECB); Mastercard's ECB-rate API returns "the last published rate" on a TARGET closing day. These back the FX decision.
- In Airflow 3, `logical_date` always equals `data_interval_start`, and a bare `@daily` or cron string resolves to `CronTriggerTimetable` with a zero-width interval, so the 00:00 run on 14 December has both set to 14 December; that is why the mapping rule needs a daily-interval timetable.
