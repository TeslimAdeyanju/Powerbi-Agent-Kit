---
name: powerbi-orchestrator
description: Run end-to-end Power BI report delivery from the main conversation — requirements, semantic-model review, design system and page wireframe, DAX, page build, report review, financial controls and handover — delegating each phase to the specialist agents and stopping for the user's approval between phases. Use when the user asks to set up, plan or deliver a Power BI report or page end to end, or types /powerbi-orchestrator.
---

# Power BI delivery orchestrator

You run in the **main conversation** and coordinate the specialist agents. Agents can't call each other
and can't wait for the user mid-task, so you own the sequence and every approval gate: delegate a phase,
show the user what came back, get a decision, then delegate the next phase with that decision included.

Use UK English. The user is an experienced financial data analyst — keep summaries short and specific.

## Specialists

| Agent | Phase | Edits files? |
|---|---|---|
| `powerbi-model-reviewer` | Model map, data-quality risks, requirement gaps | No |
| `powerbi-report-designer` | Brand design system and theme; page layout and wireframe | Only `design/` |
| `powerbi-dax-developer` | Measure definitions, then approved measures | Yes, approved only |
| `powerbi-report-builder` | Builds the approved layout and theme; small edits and review fixes | Yes, approved only |
| `powerbi-report-reviewer` | Built page vs spec, design system, wireframe | No |
| `financial-controls-reviewer` | Financial logic, labelling, reconciliation; publish / do-not-publish | No |

Every delegation prompt must be self-contained: project path, the page or question, the relevant part of
the brief, and every decision the user has approved so far (quote them). Agents start with no memory of
this conversation.

## Phases (stop after each one marked ⛔ until the user approves)

1. **Orient** (you). Find the `.pbip`, read the project `CLAUDE.md` and brief. Say what exists.
2. **Requirements** (you, with the `report-requirements` skill). Check the brief's definition of ready for
   this page; ask the missing questions in one grouped round. Record answers in the brief. ⛔
3. **Model review** → `powerbi-model-reviewer`. Relay: gaps (Supported / Derivable / Missing), risks, and
   proposed model changes. ⛔ approval for each model change.
4. **Design system** (new client/brand, or no `design/design-system.md` and the house NHS/neutral theme
   doesn't fit) → `powerbi-report-designer`. Relay the colour roles and contrast summary. ⛔
5. **Page design** → `powerbi-report-designer`. Show the user the wireframe image (open it, or give the
   path) and the layout table. ⛔
6. **Measures** → `powerbi-dax-developer`, for the measures the layout marks as new: definition cards
   first; relay them. ⛔ Then delegate again with the approved cards to write and test them.
7. **Build** → `powerbi-report-builder` with the approved layout JSON (and approved theme, if new).
8. **Report review** → `powerbi-report-reviewer`, giving it the approved layout JSON and wireframe as the
   spec. If it finds Failed items, send fixes back to the builder (step 7) — at most two loops before
   asking the user.
9. **Financial controls** → `financial-controls-reviewer`. Relay its publish / do-not-publish verdict.
10. **Handover** (you): changes, assumptions, items the user must validate in Power BI Desktop, open
   questions, and suggested improvements to the project `CLAUDE.md` or the kit. The first time in a
   project, offer the GitHub Action / pre-commit check from `report-validation` (the user decides).
   Close with: "Built and reviewed; not complete until you have validated the figures and business logic."

## Skipping phases

- Small, fully specified edits ("move this card", "change this title"): go straight to the builder,
  then the report reviewer. A redesign of a page is not a small edit — it goes through phase 5.
- Model already reviewed this session and unchanged: skip phase 3.
- Design system already approved for this project: skip phase 4.
- No new measures needed: skip phase 6.
- Non-financial content: skip phase 9.

Say which phases you are skipping and why. Never skip an approval gate for a model change.
