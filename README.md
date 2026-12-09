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

<table>
  <tr><th align="left">Agent</th><th align="left">Use for</th><th align="left">Edits files?</th></tr>
  <tr><td nowrap valign="top"><code>powerbi-model-reviewer</code></td><td valign="top">Model map, grain and data-quality risks, "can the model support X?"</td><td valign="top">No</td></tr>
  <tr><td nowrap valign="top"><code>powerbi-report-designer</code></td><td valign="top">Client design system (theme JSON, contrast report) and page wireframes (layout JSON, SVG/PNG, table)</td><td valign="top">Only the project's <code>design/</code> folder</td></tr>
  <tr><td nowrap valign="top"><code>powerbi-dax-developer</code></td><td valign="top">Measure definition cards, then writes and tests approved measures</td><td valign="top">Approved only</td></tr>
  <tr><td nowrap valign="top"><code>powerbi-report-builder</code></td><td valign="top">Builds the approved layout and theme; small edits and review fixes</td><td valign="top">Approved only</td></tr>
  <tr><td nowrap valign="top"><code>powerbi-report-reviewer</code></td><td valign="top">Built page vs spec, design system and wireframe; pass/fail fix list</td><td valign="top">No</td></tr>
  <tr><td nowrap valign="top"><code>financial-controls-reviewer</code></td><td valign="top">Financial logic, labelling, reconciliation; publish / do-not-publish</td><td valign="top">No</td></tr>
</table>

**Skills** (loaded automatically when a task matches, or by the agents):

<table>
  <tr><th align="left">Skill</th><th align="left">Purpose</th></tr>
  <tr><td nowrap valign="top"><code>powerbi-orchestrator</code></td><td valign="top">Runs the 10-phase delivery workflow, delegating to the agents, with approval gates</td></tr>
  <tr><td nowrap valign="top"><code>report-requirements</code></td><td valign="top">Project brief: purpose, audience, questions, KPI definitions, grain, time, filters; <code>templates/project-brief.md</code></td></tr>
  <tr><td nowrap valign="top"><code>semantic-model-review</code></td><td valign="top">Model map, grain/data-quality checks, requirements gap analysis; <code>scripts/model_map.py</code></td></tr>
  <tr><td nowrap valign="top"><code>finance-reporting-rules</code></td><td valign="top">Data type, fiscal calendar, signs, variance/margin definitions, reconciliation</td></tr>
  <tr><td nowrap valign="top"><code>powerbi-brand-design-system</code></td><td valign="top">Brand inputs → theme JSON (light/dark, IBCS, AA/AAA), contrast and colour-blind report, schema validation, HTML preview, <code>design-system.md</code>; <code>scripts/theme_tools.py</code>, <code>scripts/extract_brand.py</code> (palette from .pptx/.thmx/CSS/website)</td></tr>
  <tr><td nowrap valign="top"><code>powerbi-page-wireframe</code></td><td valign="top">Page layout JSON → SVG/PNG wireframe and layout table, with layout checks; draws existing pages with tab order and problems marked, and turns them back into a layout JSON; <code>scripts/wireframe.py</code></td></tr>
  <tr><td nowrap valign="top"><code>dashboard-design</code></td><td valign="top">Design system: grid, page anatomy, typography, colour, accessibility, charts, tables, slicers, navigation, numbers, RAG, checklist; <code>themes/</code></td></tr>
  <tr><td nowrap valign="top"><code>pbir-visuals</code></td><td valign="top">PBIP workflow and Git hygiene, PBIR editing, 11 templates from a working report; <code>scripts/validate_pbir.py</code> (structure, layout, accessibility and style lint), <code>scripts/restyle.py</code> (bulk restyle: house / modern-soft / ibcs presets, strip hard-coded colours; dry run first, zip backup)</td></tr>
  <tr><td nowrap valign="top"><code>dax-conventions</code></td><td valign="top"><code>_Measures</code> table, naming, format strings, DAX standards, time intelligence, RAG triple, TMDL editing</td></tr>
  <tr><td nowrap valign="top"><code>report-validation</code></td><td valign="top">Structure, design, behaviour and financial checks after every build; the handover statement; <code>scripts/check_project.py</code> plus GitHub Action and pre-commit templates</td></tr>
</table>

## The delivery flow

The orchestrator runs ten phases in five stages, handing each specialist phase to an agent. ⛔ marks an
approval gate: it stops, shows you the result, and waits for your decision.

```mermaid
%%{init: {"flowchart": {"curve": "linear"}}}%%
flowchart LR
    subgraph S1["① Plan"]
        direction TB
        P1["1 · Orient<br/><i>orchestrator</i>"] --> P2["2 · Requirements ⛔<br/><i>orchestrator</i>"]
    end
    subgraph S2["② Analyse & design"]
        direction TB
        P3["3 · Model review ⛔<br/>powerbi-model-reviewer"] --> P4["4 · Design system ⛔<br/>powerbi-report-designer"] --> P5["5 · Page design ⛔<br/>powerbi-report-designer"]
    end
    subgraph S3["③ Develop"]
        direction TB
        P6["6 · Measures ⛔<br/>powerbi-dax-developer"] --> P7["7 · Build<br/>powerbi-report-builder"]
    end
    subgraph S4["④ Assure"]
        direction TB
        P8["8 · Report review<br/>powerbi-report-reviewer<br/><i>fails → back to 7, max 2 loops</i>"] --> P9["9 · Financial controls<br/>financial-controls-reviewer"]
    end
    subgraph S5["⑤ Close"]
        direction TB
        P10["10 · Handover<br/><i>orchestrator</i>"] --> V(["You validate the figures<br/>in Power BI Desktop"])
    end

    S1 --> S2 --> S3 --> S4 --> S5

    classDef gate fill:#fff4e5,stroke:#d97706,color:#000
    classDef agent fill:#e8f1fb,stroke:#2563eb,color:#000
    classDef you fill:#eef7ee,stroke:#16a34a,color:#000
    class P2,P3,P4,P5,P6 gate
    class P7,P8,P9 agent
    class P1,P10,V you
```

Amber = approval gate · blue = agent, no gate · green = orchestrator or you.

| Shortcut | When |
|---|---|
| Skip 3 · Model review | Model already reviewed in this chat and unchanged (a model change is **never** ungated) |
| Skip 4 · Design system | A design system is already approved for the project |
| Skip 6 · Measures | No new measures needed |
| Skip 9 · Financial controls | Non-financial content |
| Straight to 7 · Build | Small, fully specified edit (not a page redesign) |

Agents start with no memory, so the orchestrator passes every approved decision in its prompt. Full
detail: [user guide §5](docs/USER_GUIDE.md#5-the-delivery-workflow-step-by-step).

## Set up (once per machine)

1. **Power BI Desktop.** File → Options → Preview features (if still listed there): enable Power BI
   Project (.pbip) save option, store semantic model using TMDL format, and store reports using enhanced
   metadata format (PBIR). Save each report as `.pbip`.
2. **Claude Code** (VS Code extension or CLI).
3. **This kit** — either way works:
   - *Copy (current setup):* copy `agents\*.md` to `~/.claude/agents/` and each folder in `skills\` to
     `~/.claude/skills/`. Re-copy after every change.
   - *Plugin:* in the Claude Code CLI, `/plugin marketplace add TeslimAdeyanju/Powerbi-Agent-Kit` then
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
