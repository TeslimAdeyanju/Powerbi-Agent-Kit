---
name: report-requirements
description: Capture and check the requirements for a Power BI report or page — purpose, audience, business questions, KPIs and their definitions, grain, time intelligence, filters, drill paths, data sources and business rules — as a project brief. Use when starting a new report, page or client project, when a request is vague, or before building anything whose KPIs or definitions haven't been written down.
---

# Report requirements brief

Nothing gets built from an unwritten requirement. Before designing a page, make sure a brief exists and
covers what that page needs.

## Where the brief lives

- In a project repo: a `## Report brief` section in the project's `CLAUDE.md` for the essentials (audience,
  questions, KPIs, grain), with detail in `docs/report_brief.md`. Keep `CLAUDE.md` short — point to docs.
- Use `templates/project-brief.md` as the starting structure.

## How to fill it

1. Read what already exists: project `CLAUDE.md`, README, docs, existing pages and measures. Pre-fill only
   what those sources state, and cite the source next to it.
2. Ask the user for everything else, **grouped and specific** (no more than about 8 questions per round),
   e.g. "Is the margin RAG threshold 0% / -2% for every sector, or sector-specific?" — not "what are the
   KPIs?".
3. Never invent a business rule, target, threshold, mapping, definition or data source. If the user
   doesn't know yet, record it under **Open questions** and design around it, visibly.
4. For every KPI record: name, business definition, calculation (numerator / denominator), unit, grain,
   favourable direction, RAG thresholds (with their source), and whether it is actual, budget, forecast
   or target data.
5. When the brief is complete enough for the page requested, run `semantic-model-review` for the gap
   analysis.

## Definition of ready (per page)

- [ ] Audience and the decision the page supports are stated.
- [ ] 1–3 business questions the page answers.
- [ ] Every KPI on the page has a written definition and unit.
- [ ] Grain and period (e.g. financial year, month) are stated; fiscal year start known.
- [ ] Comparisons (prior year, budget, target) named, with their data source.
- [ ] Filters and drill paths listed.
- [ ] A wireframe, sketch or reference screenshot — or explicit agreement to use the standard page anatomy.
