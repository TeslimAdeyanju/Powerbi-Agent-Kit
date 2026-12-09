# powerbi-agent-kit — user guide

How to install the kit, set up a project, and use its agents, skills and scripts to deliver Power BI
reports, from requirements to a reviewed, publish-ready page.

- [1. What the kit is](#1-what-the-kit-is)
- [2. How it works: orchestrator, agents, skills, scripts](#2-how-it-works)
- [3. Install](#3-install)
- [4. Set up a project](#4-set-up-a-project)
- [5. The delivery workflow, step by step](#5-the-delivery-workflow-step-by-step)
- [6. The agents](#6-the-agents)
- [7. The skills](#7-the-skills)
- [8. The scripts](#8-the-scripts)
- [9. Recipes for common jobs](#9-recipes-for-common-jobs)
- [10. Where files go](#10-where-files-go)
- [11. Updating the kit](#11-updating-the-kit)
- [12. Troubleshooting](#12-troubleshooting)

---

## 1. What the kit is

A set of [Claude Code](https://claude.com/claude-code) **agents**, **skills** and **scripts** for building
Power BI reports saved as **PBIP projects**: the report as PBIR JSON files, the semantic model as TMDL.
Because the report is stored as text files, Claude can read, design, edit and check it.

It gives every project the same way of working:

- **The same standards**: one design system (grid, page anatomy, colour, typography, accessibility,
  number formats, RAG status), DAX conventions and financial-reporting rules.
- **Approval gates**: nothing is built until you have approved the requirements, the design and the
  measures. Read-only reviewers check the work after it is built.
- **Automated checks**: scripts that map the model, lint the report (structure, layout, contrast, alt
  text, tab order, fonts), check themes for contrast and colour-blindness, and run in CI.

It sits on top of Microsoft's `powerbi-authoring` plugin (file-format rules and the Power BI MCP server).
Microsoft's plugin knows the file formats; this kit adds the design system, the workflow and the checks.

**You need:** Power BI Desktop with PBIP/PBIR/TMDL saving turned on, VS Code with the Claude Code
extension (or the Claude Code CLI), Python 3.10+ (scripts use the standard library only; `jsonschema`
is optional), and Git.

---

## 2. How it works

```mermaid
flowchart LR
    U([You]) <--> O[powerbi-orchestrator<br/>skill, main chat]
    O --> MR[powerbi-model-reviewer<br/>read-only]
    O --> RD[powerbi-report-designer<br/>writes design/ only]
    O --> DX[powerbi-dax-developer<br/>approved measures]
    O --> RB[powerbi-report-builder<br/>approved layout]
    O --> RR[powerbi-report-reviewer<br/>read-only]
    O --> FC[financial-controls-reviewer<br/>read-only]
    MR & RD & DX & RB & RR & FC -.use.-> S[(Skills + scripts)]
```

| Piece | What it is | How it is used |
|---|---|---|
| **Orchestrator** (`powerbi-orchestrator`) | A skill that runs in your main chat | Runs the end-to-end workflow, calls each agent in turn, and **stops for your approval** between phases. Agents can't call each other or pause to ask you a question, so the orchestrator handles the sequence. |
| **Agents** (6) | Specialists, each with its own instructions and tool limits | Called by the orchestrator, or by you directly ("Use the powerbi-report-reviewer agent on …"). Each starts fresh, so the prompt it gets must contain everything it needs. |
| **Skills** (10) | Written standards and procedures | Loaded automatically when a task matches, or by an agent. They hold the rules: the design system, DAX conventions, finance rules, PBIR anatomy, validation steps. |
| **Scripts** | Python tools inside the skills | Run by the agents (or by you) to build themes, draw wireframes, validate reports, restyle visuals and map models. |

**Precedence:** the project's own `CLAUDE.md` and brief override the kit. A client `design/design-system.md`
overrides the house design rules. The kit's defaults apply everywhere else.

---

## 3. Install

### 3.1 Power BI Desktop (once)

File → Options → Preview features (if listed): turn on **Power BI Project (.pbip) save option**, **Store
semantic model using TMDL format** and **Store reports using enhanced metadata format (PBIR)**. Save each
report as `.pbip`.

### 3.2 The kit

Choose one method.

**A. Copy (recommended in VS Code).** Clone the repository, then copy:

```powershell
git clone https://github.com/TeslimAdeyanju/Powerbi-Agent-Kit.git
Copy-Item powerbi-agent-kit\agents\*.md  $HOME\.claude\agents\
Copy-Item powerbi-agent-kit\skills\*     $HOME\.claude\skills\ -Recurse -Force
```

Keep the clone as the **master copy**. Make all changes there and copy them again (see §11).

**B. Plugin (Claude Code CLI).**

```
/plugin marketplace add TeslimAdeyanju/Powerbi-Agent-Kit
/plugin install powerbi-agent-kit@powerbi-agent-kit
```

Installed as a plugin, skills appear as `powerbi-agent-kit:<skill>`. The agents handle either name.

### 3.3 Microsoft's Power BI plugin (recommended)

In the CLI:

```
/plugin marketplace add microsoft/skills-for-fabric
/plugin install powerbi-authoring@fabric-collection
```

The VS Code extension has no `/plugin` command. Add this to `~/.claude/settings.json` instead (merge it
with what is already there) and start a new chat:

```json
"extraKnownMarketplaces": {
  "fabric-collection": { "source": { "source": "github", "repo": "microsoft/skills-for-fabric" } }
},
"enabledPlugins": { "powerbi-authoring@fabric-collection": true }
```

`fabric-skills@fabric-collection` is the full Fabric bundle, if you need lakehouses, notebooks or
pipelines. `skills-for-fabric`, `fabric-authoring`, `fabric-consumption` and `fabric-operations` are
deprecated names. The plugin's MCP server needs Node.js 18+. Check which tools it allows in `/mcp` before
using it on a model you care about.

### 3.4 Check the install

Start a **new chat** (agents and skills load when a chat starts), then:

- `/agents` should list the six agents.
- Ask "what Power BI skills do you have?". It should name the ten skills.

---

## 4. Set up a project

1. **Save the report as `.pbip`.** You get `Name.pbip`, `Name.Report/` and `Name.SemanticModel/`.
2. **Put it in Git** (recommended). Every change Claude makes can then be reviewed as a diff and undone.
3. **Write a short project `CLAUDE.md`** at the repository root: the domain rules (fiscal year,
   currency/units, sign conventions), where the data comes from, table names, and anything that differs
   from the kit. Point it at the brief.
4. **Start a brief:** copy `skills/report-requirements/templates/project-brief.md` to
   `docs/report_brief.md`. The orchestrator fills in the gaps with you in phase 2.
5. **`.gitignore`** should exclude `.claude/settings.local.json`, `.env*`, `*.pbix`,
   `**/.pbi/cache.abf`, `**/.pbi/localSettings.json`, `*.restyle-backup-*.zip` and local data folders.
6. **Optional: automate the checks** (§9.9).

**Close Power BI Desktop before Claude edits report or model files**, and reopen the `.pbip` afterwards
to see the changes. Desktop does not reload files that change while it is open, and saving from Desktop
would overwrite Claude's edits.

---

## 5. The delivery workflow, step by step

Start it with `/powerbi-orchestrator` and a sentence about what you need, for example:

> /powerbi-orchestrator I need a Cash Flow page for the finance committee.

The orchestrator works through ten phases. ⛔ marks a gate: it stops, shows you the result, and waits for
your decision before going on.

| # | Phase | Done by | You receive | Gate |
|---|---|---|---|---|
| 1 | **Orient** | orchestrator | What exists: the `.pbip`, pages, the model, the brief | |
| 2 | **Requirements** | orchestrator + `report-requirements` | One grouped round of questions: purpose, audience, business questions, KPI definitions, grain, time, filters, drill paths. Answers go into the brief | ⛔ |
| 3 | **Model review** | `powerbi-model-reviewer` | Model map; data-quality risks; each requirement marked *Supported / Derivable / Missing*; proposed model changes | ⛔ per model change |
| 4 | **Design system** (new client or brand only) | `powerbi-report-designer` | `theme.json`, contrast and colour-blind report, HTML preview, `design-system.md` | ⛔ |
| 5 | **Page design** | `powerbi-report-designer` | Wireframe image (SVG/PNG), layout table, `layout.json` | ⛔ |
| 6 | **Measures** | `powerbi-dax-developer` | Definition cards (name, DAX, format, meaning, tests). After approval: measures written to TMDL and tested | ⛔ |
| 7 | **Build** | `powerbi-report-builder` | Page built exactly to the approved layout; validator run | |
| 8 | **Report review** | `powerbi-report-reviewer` | Pass/fail checklist against the spec, the design system and the wireframe. Failures go back to the builder (at most two loops) | |
| 9 | **Financial controls** | `financial-controls-reviewer` | Checks of definitions, signs, variances, labelling and reconciliation; **publish / do-not-publish** | |
| 10 | **Handover** | orchestrator | Changes, assumptions, what you must check in Desktop, open questions, suggested improvements | |

**Phases are skipped when they aren't needed:**

- **A small, fully specified edit** ("move this card 10 px right") goes straight to the builder and then
  the reviewer. A redesign is never a small edit.
- **Phase 3** is skipped if the model was already reviewed in this chat and hasn't changed.
- **Phase 4** is skipped if a design system is already approved.
- **Phase 6** is skipped if no new measures are needed.
- **Phase 9** is skipped for non-financial content.

**The work is not finished until you have checked the figures.** Every handover ends with "Built and
reviewed; not complete until you have validated the figures and business logic". The checks prove the
structure and the logic are consistent, not that the numbers match your source systems.

---

## 6. The agents

You can call any agent directly by naming it in a request: "Use the `<agent>` agent to …".

### `powerbi-model-reviewer` (read-only)

- **Use it** before building on a model, or to answer "can the model support X?"
- **It reads** the TMDL (tables, columns, measures, relationships, partitions) and the brief. It runs
  `model_map.py`.
- **It returns:**
  - A model map: table roles, grain, keys, relationships, date tables, measures, data sources.
  - Risks: ambiguous paths, many-to-many relationships, bidirectional filters, missing date table,
    implicit measures, hard-coded paths.
  - A gap analysis of the requirements against the model, with proposals.
- **It never** changes the model.
- **Example:** "Use the powerbi-model-reviewer agent: can this model support budget vs actual by month?"

### `powerbi-report-designer` (writes only `design/`)

- **Use it** for a new client theme or design system, or to plan or redesign a page.
- **Design system:**
  - It proposes colours from a brand deck, theme file, stylesheet or website (`extract_brand.py`) and
    confirms them with you.
  - It builds the theme (`theme_tools.py build`, with optional IBCS and AAA options).
  - It checks contrast and colour-blind separation, validates the theme against Microsoft's schema, and
    writes an HTML preview.
  - It writes `design-system.md`, which lists only what differs from the house rules.
- **Page design:**
  - It chooses visuals from the chart-selection table and places them on the grid.
  - It writes `layout.json`, renders the wireframe and looks at the image itself.
  - It writes the layout table: position, fields, filters, interactions and purpose of every visual.
  - When redesigning a page that already exists, it draws the current page first
    (`wireframe.py --report`), so you see "current" next to "proposed".
- **It never** edits report or model files.
- **Example:** "Use the powerbi-report-designer agent to design an Income & Expenditure page from the
  brief."

### `powerbi-dax-developer` (approved measures only)

- **Use it** to create, review or fix measures.
- **It works in two steps:**
  1. It proposes definition cards: name, DAX, format string, plain-English meaning, test cases.
  2. Once you have approved them, it writes them to `_Measures.tmdl` and keeps the project's measure
     catalogue in step.
- **It follows** `dax-conventions`: the `_Measures` table, unit suffixes, `DIVIDE`, the RAG triple plus a
  text colour for coloured cards, and distinct counts across periods.
- **Example:** "Use the powerbi-dax-developer agent to define prior-year and variance measures for
  income."

### `powerbi-report-builder` (approved work only)

- **Use it** to build an approved layout, apply an approved theme, make fully specified edits, apply
  review fixes, or restyle in bulk.
- **It builds from templates** taken from a working report: new IDs, reading-order `tabOrder`, measures
  only (no implicit aggregations). It runs the validator before returning.
- **Bulk restyle:** `restyle.py`. It shows the change list first, takes a zip backup before applying,
  then re-runs to confirm there is nothing left to change.
- **It never** redesigns. If something can't be built as drawn, it reports the problem back.

### `powerbi-report-reviewer` (read-only)

- **Use it** after any build or change.
- **It checks:**
  - Structure, by running the validator.
  - Each visual against the spec.
  - The design-system checklist: grid, container style, units, RAG bound to the metric shown, contrast,
    alt text, tab order.
  - Differences from a reference screenshot.
  - A list of things only Desktop can confirm.
- **It returns** a pass/fail checklist with a fix for every failure.

### `financial-controls-reviewer` (read-only)

- **Use it** before publishing anything financial.
- **It checks:**
  - Data type: actual, budget, forecast or prior year.
  - Fiscal calendar, currency and units.
  - Signs, and favourable/adverse direction.
  - Margins and ratios computed from totals (not averaged), and no mixing of grain.
  - Labelling.
  - Reconciliation to a control total. It gives you the DAX to run if it can't run it.
- **It returns** a **publish / do-not-publish** recommendation with reasons.

---

## 7. The skills

| Skill | Holds | Used by |
|---|---|---|
| `powerbi-orchestrator` | The 10-phase workflow and its gates | You (`/powerbi-orchestrator`) |
| `report-requirements` | Brief template and definition of ready | Orchestrator |
| `semantic-model-review` | Model-map method, risk list; `model_map.py` | Model reviewer |
| `finance-reporting-rules` | Data types, fiscal calendar, signs, variance and margin definitions, reconciliation | DAX developer, both reviewers, designer |
| `powerbi-brand-design-system` | Brand inputs → theme and design system; `theme_tools.py`, `extract_brand.py` | Designer |
| `powerbi-page-wireframe` | Layout JSON format, wireframe and table; `wireframe.py` | Designer |
| `dashboard-design` | The house design system and review checklist; `themes/nhs.json`, `themes/neutral.json` | Everyone |
| `pbir-visuals` | PBIR anatomy, 11 templates, theme application, Git hygiene; `validate_pbir.py`, `restyle.py` | Builder, reviewer |
| `dax-conventions` | Measure naming, formats, patterns, safe TMDL editing | DAX developer, builder |
| `report-validation` | Four-level validation, handover shape; `check_project.py`, CI templates | Builder, reviewer, orchestrator |

---

## 8. The scripts

Run from the kit folder, or with the full path to `~/.claude/skills/<skill>/scripts/`. Always pass
`-X utf8` on Windows so £ and other non-ASCII characters print correctly.

| Script | Does | Typical command |
|---|---|---|
| `semantic-model-review/scripts/model_map.py` | Model map and structural risks from TMDL | `python -X utf8 model_map.py "Name.SemanticModel"` |
| `pbir-visuals/scripts/validate_pbir.py` | Report lint (see below). Exit 1 on any ERROR | `python -X utf8 validate_pbir.py "Name.Report" [--page "Page"] [--style executive] [--fonts "Client Font"]` |
| `pbir-visuals/scripts/restyle.py` | Restyles many visuals at once. Dry run by default | `python -X utf8 restyle.py "Name.Report" --preset house --strip` then add `--apply` |
| `powerbi-page-wireframe/scripts/wireframe.py` | Layout JSON → SVG and Markdown table; or draws a built page | `python -X utf8 wireframe.py design/pages/x.layout.json --svg x.svg --md x.md` |
| | | `python -X utf8 wireframe.py --report "Name.Report" --page "Page" --svg now.svg --emit-layout x.layout.json` |
| `powerbi-brand-design-system/scripts/extract_brand.py` | Proposes colours and fonts from `.pptx/.potx/.thmx/.css/.html/.svg` or a URL | `python -X utf8 extract_brand.py brand.pptx` |
| `powerbi-brand-design-system/scripts/theme_tools.py` | `build`, `check`, `validate`, `preview` a theme | `python -X utf8 theme_tools.py check theme.json --out contrast-report.md` |
| `report-validation/scripts/check_project.py` | Validates every report in a folder (used by CI and pre-commit) | `python -X utf8 check_project.py . [--strict]` |

**What `validate_pbir.py` checks** (ERROR = must fix, WARN = review):

- **Structure:** files parse; names match folders; `pages.json` matches the page folders.
- **Fields:** every measure and column a visual uses exists in the model.
- **Layout:**
  - Visuals stay on the page and don't overlap.
  - Positions are on the 5 px grid and inside the 10 px margin.
  - At most 8 data visuals per page (`--style`: executive 6, analytical 12, operational 14).
- **Units:** pre-scaled measures (£m, £bn) set display units on the axis, so values aren't scaled twice.
- **Contrast:** WCAG contrast of text against its background, including backgrounds coloured by a
  measure. A text-colour measure and a background-colour measure driven by the same RAG status are
  checked status by status.
- **Accessibility:**
  - Fonts at least 8 pt (9 pt recommended), from the allowed list.
  - Alt text on every data visual.
  - Tab order follows reading order.
- **Naming:** no "Sum of …" titles, no default page names, no more than 6 hard-coded colours in one
  visual.
- **Navigation:** drill-through pages have a back button, and navigation buttons point at pages that
  exist.

---

## 9. Recipes for common jobs

### 9.1 A new report or page, end to end

`/powerbi-orchestrator <what you need and who it is for>`. Answer the grouped questions, then approve or
amend at each ⛔. Review the final handover, then validate the figures in Desktop.

### 9.2 A new page in a report you already have

`/powerbi-orchestrator Add a Workforce page …`. The orchestrator skips the phases already covered (design
system, recent model review) and goes to page design.

### 9.3 Redesign an existing page

"Use the powerbi-report-designer agent to redesign the Benchmarking page." It draws the current page
(tab order and problems marked), proposes a new layout from it, and waits for approval. Then: "Use the
powerbi-report-builder agent to build the approved layout `design/pages/benchmarking.layout.json`."

### 9.4 Theme for a new client

"Use the powerbi-report-designer agent to create a design system for <client>. Brand deck attached:
<path>.pptx." Confirm the proposed colours. Review the contrast report and the HTML preview, then approve.
The builder applies the theme when you ask.

### 9.5 Add or fix measures

"Use the powerbi-dax-developer agent to create net surplus margin with RAG status." Approve the
definition cards, and it writes and tests them.

### 9.6 Restyle a whole report

"Use the powerbi-report-builder agent to apply the house container style to every visual and remove the
hard-coded colours." You get the dry-run change list first. On approval it applies the changes (with a
zip backup) and validates the result.

### 9.7 Fix accessibility findings (worked example)

The validator reported RAG cards with dark text on red (3.18:1) and green (4.00:1), and no alt text on 34
visuals. The fix:

1. **DAX developer:** add `X RAG Text Colour` beside each `X RAG Colour`. It returns white on red and
   green, and dark on amber and grey, from the same status:
   `SWITCH([X RAG], "Red", "#FFFFFF", "Green", "#FFFFFF", "#252423")`.
2. **Builder:** bind each RAG card's value `fontColor` to that measure. Set the value to 22 pt, because
   white on green (3.87:1) passes only for large text.
3. **Builder:** write alt text for every data visual, saying what it shows ("Bar chart: EBITDA margin
   percentage by trust sector.").
4. **Reviewer:** run the validator. The paired check confirms every status passes, and no alt-text
   warnings remain.

### 9.8 Review before publishing

"Use the powerbi-report-reviewer agent on the Executive Summary page", then "Use the
financial-controls-reviewer agent on the Executive Summary page before I publish." Act on the
do-not-publish reasons, if there are any.

### 9.9 Check every commit and pull request automatically

- **GitHub Action:** copy `skills/report-validation/templates/github-workflow-powerbi.yml` to
  `.github/workflows/powerbi-validate.yml`. Each push or pull request that touches the report or model is
  validated, and any ERROR fails the check.
- **Pre-commit hook:** copy `skills/report-validation/templates/pre-commit-config.yaml` to
  `.pre-commit-config.yaml`, then run `pip install pre-commit` and `pre-commit install`. A commit that
  introduces an ERROR is blocked.

---

## 10. Where files go

```
<project>/
├── CLAUDE.md                     project rules (override the kit)
├── docs/report_brief.md          requirements and KPI definitions
├── design/                       written by powerbi-report-designer only
│   ├── theme.json  theme-dark.json  contrast-report.md  theme-preview.html  design-system.md
│   └── pages/<slug>.layout.json  <slug>.svg / .png  <slug>.md   (approved layouts)
├── Name.pbip
├── Name.Report/definition/pages/<id>/visuals/<id>/visual.json    built by powerbi-report-builder
└── Name.SemanticModel/definition/tables/_Measures.tmdl           measures by powerbi-dax-developer
```

Nothing in `design/` affects the report until it is approved and the builder applies it.

---

## 11. Updating the kit

1. Edit the **master copy** (your clone), never the copies in `~/.claude`. Those get overwritten.
2. Bump `version` in `.claude-plugin/plugin.json`.
3. Re-copy `agents\*.md` → `~/.claude/agents/` and `skills\*` → `~/.claude/skills/`. If you installed it
   as a plugin, push and run `/plugin marketplace update powerbi-agent-kit` instead.
4. Start a **new chat**.

Lessons from a project worth keeping (a rule, a pattern, a check) belong in the kit's skills. Rules that
apply to one project only belong in that project's `CLAUDE.md`.

---

## 12. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `/plugin isn't available in this environment` | You are in the VS Code extension. Use the `settings.json` method (§3.3), or the CLI. |
| Agents or skills don't appear | They load when a chat starts. Start a new chat and check with `/agents`. |
| Changes don't show in Power BI Desktop | Desktop was open during the edit. Close it without saving, then reopen the `.pbip`. |
| Desktop refuses to open the report after an edit | Run `validate_pbir.py` and fix the ERRORs. If a restyle caused it, unzip the `*.restyle-backup-*.zip`, or `git checkout` the files. |
| `UnicodeEncodeError` or garbled £ | Run the scripts with `python -X utf8`. |
| `fatal: detected dubious ownership` (network drive) | Run `git config --global --add safe.directory '<path>'`, or use `git -c safe.directory=* …`. |
| Validator: "semantic model not found" | Pass `--model <Name.SemanticModel>` when the model isn't next to the report. |
| Validator: contrast warning on a RAG card | Add an `X RAG Text Colour` measure and set the value to 18 pt or more (§9.7). |
| `theme_tools.py validate` says jsonschema is missing | Run `pip install jsonschema`. A pass means the theme is well-formed. Still import it in Desktop once, because the schema accepts property names it doesn't know. |
