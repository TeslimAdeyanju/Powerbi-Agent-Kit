# powerbi-agent-kit

A Claude Code plugin that holds one consistent, governed way of building Power BI reports as **PBIP
projects** (PBIR report JSON + TMDL semantic model): reusable standards, an agent with approval gates, and
scripts that check the model and the report.

It is a standalone project (`X:\MicrosoftPowerBI\powerbi-agent-kit`, formerly `powerbi-design-kit`) used by
every Power BI project, not part of any one of them.

**New here? Read the [user guide](docs/USER_GUIDE.md)**: install, project setup, the 10-step delivery
workflow, every agent and script, recipes and troubleshooting.

## How the layers fit

| Layer | Where | Applies to |
|---|---|---|
| Global standards | **this plugin** (skills + agent) | every Power BI project you open |
| File-format and model tooling | Microsoft's `powerbi-authoring` plugin and Power BI MCP server | every project |
| Project rules and requirements | each project's `CLAUDE.md` + `docs/report_brief.md` | that project only, and overrides the kit |

## What's inside

**Start here:** type `/powerbi-orchestrator` (or ask for a report to be delivered end to end). The
orchestrator is a skill that runs in your main chat, so it can call the agents below and stop for your
approval between phases — agents can't call each other or pause for you.

**Agents** (the orchestrator calls them, or call one directly: "Use the powerbi-model-reviewer agent to …"):

| Agent | Use for | Edits files? |
|---|---|---|
| `powerbi-model-reviewer` | Model map, grain and data-quality risks, "can the model support X?" | No |
| `powerbi-report-designer` | Client design system (theme JSON, contrast report) and page wireframes (layout JSON, SVG/PNG, table) | Only the project's `design/` folder |
| `powerbi-dax-developer` | Measure definition cards, then writes and tests approved measures | Approved only |
| `powerbi-report-builder` | Builds the approved layout and theme; small edits and review fixes | Approved only |
| `powerbi-report-reviewer` | Built page vs spec, design system and wireframe; pass/fail fix list | No |
| `financial-controls-reviewer` | Financial logic, labelling, reconciliation; publish / do-not-publish | No |

**Skills** (loaded automatically when a task matches, or by the agents):

| Skill | Purpose |
|---|---|
| `powerbi-orchestrator` | Runs the 10-phase delivery workflow, delegating to the agents, with approval gates |
| `report-requirements` | Project brief: purpose, audience, questions, KPI definitions, grain, time, filters; `templates/project-brief.md` |
| `semantic-model-review` | Model map, grain/data-quality checks, requirements gap analysis; `scripts/model_map.py` |
| `finance-reporting-rules` | Data type, fiscal calendar, signs, variance/margin definitions, reconciliation |
| `powerbi-brand-design-system` | Brand inputs → theme JSON (light/dark, IBCS, AA/AAA), contrast and colour-blind report, schema validation, HTML preview, `design-system.md`; `scripts/theme_tools.py`, `scripts/extract_brand.py` (palette from .pptx/.thmx/CSS/website) |
| `powerbi-page-wireframe` | Page layout JSON → SVG/PNG wireframe and layout table, with layout checks; draws existing pages with tab order and problems marked, and turns them back into a layout JSON; `scripts/wireframe.py` |
| `dashboard-design` | Design system: grid, page anatomy, typography, colour, accessibility, charts, tables, slicers, navigation, numbers, RAG, checklist; `themes/` |
| `pbir-visuals` | PBIP workflow and Git hygiene, PBIR editing, 11 templates from a working report; `scripts/validate_pbir.py` (structure, layout, accessibility and style lint), `scripts/restyle.py` (bulk restyle: house / modern-soft / ibcs presets, strip hard-coded colours; dry run first, zip backup) |
| `dax-conventions` | `_Measures` table, naming, format strings, DAX standards, time intelligence, RAG triple, TMDL editing |
| `report-validation` | Structure, design, behaviour and financial checks after every build; the handover statement; `scripts/check_project.py` plus GitHub Action and pre-commit templates |

## The delivery flow

The orchestrator runs ten phases in your main chat and hands each specialist phase to an agent. ⛔ marks
an approval gate: it stops, shows you the result, and waits for your decision before going on.

```mermaid
flowchart TD
    U([You: /powerbi-orchestrator + request]) --> P1

    P1["1 · Orient<br/><i>orchestrator</i><br/>find .pbip, read CLAUDE.md + brief"]
    P1 --> P2["2 · Requirements<br/><i>orchestrator + report-requirements</i><br/>fill gaps in docs/report_brief.md"]
    P2 --> G2{⛔ Approve brief?}
    G2 -- revise --> P2
    G2 -- approved --> S3{Model reviewed<br/>and unchanged?}

    S3 -- no --> P3["3 · Model review<br/><b>powerbi-model-reviewer</b><br/>gaps, risks, proposed changes"]
    P3 --> G3{⛔ Approve each<br/>model change}
    G3 --> S4
    S3 -- "yes: skip" --> S4

    S4{Design system<br/>already approved?}
    S4 -- no --> P4["4 · Design system<br/><b>powerbi-report-designer</b><br/>theme JSON, contrast report"]
    P4 --> G4{⛔ Approve theme?}
    G4 -- revise --> P4
    G4 -- approved --> P5
    S4 -- "yes: skip" --> P5

    P5["5 · Page design<br/><b>powerbi-report-designer</b><br/>layout JSON, wireframe, layout table"]
    P5 --> G5{⛔ Approve wireframe?}
    G5 -- revise --> P5
    G5 -- approved --> S6{New measures<br/>needed?}

    S6 -- yes --> P6a["6a · Measure cards<br/><b>powerbi-dax-developer</b>"]
    P6a --> G6{⛔ Approve cards?}
    G6 -- revise --> P6a
    G6 -- approved --> P6b["6b · Write + test measures<br/><b>powerbi-dax-developer</b>"]
    P6b --> P7
    S6 -- "no: skip" --> P7

    P7["7 · Build<br/><b>powerbi-report-builder</b><br/>approved layout + theme"]
    P7 --> P8["8 · Report review<br/><b>powerbi-report-reviewer</b><br/>built page vs spec"]
    P8 --> R8{Pass?}
    R8 -- "fail (≤ 2 loops)" --> P7
    R8 -- "still failing" --> ASK([Ask you how to proceed])
    R8 -- pass --> S9{Financial<br/>content?}

    S9 -- yes --> P9["9 · Financial controls<br/><b>financial-controls-reviewer</b><br/>publish / do-not-publish"]
    P9 --> P10
    S9 -- "no: skip" --> P10

    P10["10 · Handover<br/><i>orchestrator</i><br/>changes, assumptions, items to validate"]
    P10 --> V([You validate figures in Power BI Desktop])

    SMALL([Small, fully specified edit]) -. shortcut .-> P7

    classDef gate fill:#fff4e5,stroke:#d97706,color:#000
    classDef agent fill:#e8f1fb,stroke:#2563eb,color:#000
    classDef you fill:#eef7ee,stroke:#16a34a,color:#000
    class G2,G3,G4,G5,G6 gate
    class P3,P4,P5,P6a,P6b,P7,P8,P9 agent
    class U,V,ASK,SMALL you
```

Blue boxes are agents (they start with no memory, so the orchestrator passes every approved decision in
its prompt); amber diamonds are your approval gates. A model change always goes through its gate, even
when other phases are skipped. Full detail: [user guide §5](docs/USER_GUIDE.md#5-the-delivery-workflow-step-by-step).

## Set up (once per machine)

1. **Power BI Desktop.** File → Options → Preview features (if still listed there): enable Power BI
   Project (.pbip) save option, store semantic model using TMDL format, and store reports using enhanced
   metadata format (PBIR). Save each report as `.pbip`.
2. **Claude Code** (VS Code extension or CLI).
3. **This kit** — either way works:
   - *Copy (current setup):* copy `agents\*.md` to `~/.claude/agents/` and each folder in `skills\` to
     `~/.claude/skills/`. Re-copy after every change.
   - *Plugin:* in the Claude Code CLI, `/plugin marketplace add TeslimAdeyanju/powerbi-agent-kit` then
     `/plugin install powerbi-agent-kit@powerbi-agent-kit` (or the local folder path before it is on
     GitHub). The VS Code extension has no `/plugin` command — use the settings below instead.
4. **Microsoft's Power BI skills and MCP server** (recommended). In the CLI:
   `/plugin marketplace add microsoft/skills-for-fabric` then
   `/plugin install powerbi-authoring@fabric-collection`. In VS Code, add this to `~/.claude/settings.json`
   and start a new chat:
   ```json
   "extraKnownMarketplaces": {
     "fabric-collection": { "source": { "source": "github", "repo": "microsoft/skills-for-fabric" } }
   },
   "enabledPlugins": { "powerbi-authoring@fabric-collection": true }
   ```
   (`fabric-skills@fabric-collection` is the full Fabric bundle; `skills-for-fabric`, `fabric-authoring`,
   `fabric-consumption` and `fabric-operations` are deprecated names.) Needs Node.js 18+. The plugin registers the Power BI MCP server; review which tools it allows (read vs
   write) in `/mcp` before using it on a model you care about.
5. Restart Claude Code; check with `/agents` and `/skills`.

## Set up (per project)

- Keep the project's `CLAUDE.md` short: domain rules, table names, where data comes from, and a pointer to
  `docs/report_brief.md` (start from `skills/report-requirements/templates/project-brief.md`).
- Make sure `.gitignore` excludes `.claude/settings.local.json`, `.env*`, `*.pbix`, the PBIP cache
  (`**/.pbi/cache.abf`, `**/.pbi/localSettings.json`), restyle backups (`*.restyle-backup-*.zip`) and any
  local data folders.
- Optional: copy the GitHub Action and/or pre-commit config from `skills/report-validation/templates/` so
  every push or commit is checked.

## Use

- "/powerbi-orchestrator I need a Cash Flow page for the finance committee." — asks for missing
  requirements, has the model reviewed, proposes, and waits for your approval at each phase.
- "Use the powerbi-report-reviewer agent on the Workforce page."
- "Use the powerbi-model-reviewer agent: can this model support budget vs actual?"
- "Use the powerbi-dax-developer agent to define prior-year and variance measures for income."
- "Use the financial-controls-reviewer agent on the Executive Summary page before I publish."
- Scripts directly:
  ```
  python -X utf8 skills/semantic-model-review/scripts/model_map.py "<Name.SemanticModel>"
  python -X utf8 skills/pbir-visuals/scripts/validate_pbir.py "<Name.Report>" [--style executive] [--fonts "Client Font"]
  python -X utf8 skills/pbir-visuals/scripts/restyle.py "<Name.Report>" --preset house --strip      # dry run; add --apply
  python -X utf8 skills/powerbi-page-wireframe/scripts/wireframe.py --report "<Name.Report>" --page "Page" --svg page.svg
  python -X utf8 skills/powerbi-brand-design-system/scripts/extract_brand.py brand.pptx
  python -X utf8 skills/powerbi-brand-design-system/scripts/theme_tools.py check theme.json
  python -X utf8 skills/report-validation/scripts/check_project.py .
  ```

Close Power BI Desktop before the agent edits files; reopen the `.pbip` to see the changes.

## Changing the standards

Edit the skills here (the master copy), bump `version` in `.claude-plugin/plugin.json`, then re-copy to
`~/.claude` (or push and run `/plugin marketplace update powerbi-agent-kit` if installed as a plugin) and
start a new chat.
