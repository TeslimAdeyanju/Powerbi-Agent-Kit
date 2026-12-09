---
name: pbir-visuals
description: How to create and edit Power BI report pages and visuals as PBIR JSON files in a PBIP project — folder layout, page.json/pages.json, visual.json anatomy, field bindings, formatting literals, measure-driven colours — with house-style templates and a validator script. Use when adding, moving, restyling or rebinding visuals or pages by editing files.
---

# Editing PBIR report files

If Microsoft's `powerbi-authoring` plugin is installed, prefer its report-authoring skill for schema
questions; this skill adds the house templates and checks. Either way: **copy structure from an existing
visual or a template — never write PBIR JSON from memory.** Power BI Desktop must be **closed** while you
edit, then reopened to see the result.

## Folder layout

```
<Name>.Report/
  definition/
    report.json                 theme registration (themeCollection), report-level settings
    pages/
      pages.json                pageOrder (array of page folder names) + activePageName
      <pageId>/page.json        displayName, width 1600, height 900, background
      <pageId>/visuals/<visualId>/visual.json
  StaticResources/RegisteredResources/<Theme>.json
<Name>.SemanticModel/definition/tables/*.tmdl   tables, columns, measures (_Measures.tmdl)
```

- IDs are 20 lowercase hex characters, and the JSON `name` must equal the folder name. Generate with
  `python -c "import secrets;print(secrets.token_hex(10))"`.
- A new page needs: its folder, `page.json`, **and** its ID appended to `pages.json` `pageOrder`.
- Deleting a visual = deleting its folder. Deleting a page = folder + `pageOrder` entry (and fix
  `activePageName` if it pointed there).

## PBIP workflow and Git hygiene

- Work only on a `.pbip` saved with TMDL and PBIR formats on. If a report is in PBIR-Legacy (a single
  `report.json` holding all visuals, no `definition/pages/` folder), stop and ask the user to upgrade it in
  Desktop — don't hand-convert.
- **Close Power BI Desktop before editing files**; Desktop overwrites external edits when it saves. After
  editing, the user reopens the `.pbip` and checks the page.
- Work on a branch; one logical change per commit (e.g. "add Cash Flow page", "add RAG measures").
  Commit only when the user asks.
- `.gitignore` must exclude: `**/.pbi/localSettings.json`, `**/.pbi/cache.abf`, `*.pbix`,
  `.claude/settings.local.json`, `.env*`, and any local data folders. Check it before the first commit.
- Never commit credentials or connection strings. Data-source paths in TMDL partitions are part of the
  model — flag absolute local paths (e.g. `C:\Users\…`, `X:\…`) as a portability risk rather than
  silently changing them.
- Review diffs before handing back: a visual edit should touch only that visual's `visual.json` (plus
  `pages.json` for new pages and `_Measures.tmdl` for new measures).

## Applying a theme

1. Copy the approved theme JSON to `<Name>.Report/StaticResources/RegisteredResources/<ThemeName>.json`
   (`<ThemeName>` = file name without spaces; keep the JSON's `name` as is).
2. In `definition/report.json`: set `themeCollection.customTheme.name` to `<ThemeName>` (type
   `RegisteredResources`, keep `reportVersionAtImport` from the existing entry), and in `resourcePackages`
   → the `RegisteredResources` package, add or replace the item
   `{ "name": "<ThemeName>", "path": "RegisteredResources/<ThemeName>.json", "type": "CustomTheme" }`.
   Remove the old custom-theme item and file only if nothing else references it.
3. Hard-coded colours in visuals (`'#003087'` literals) don't follow the theme — list them and update the
   ones the design system says should change (e.g. title bar, KPI value colour).
4. The user must reopen the `.pbip` and check the theme loaded (Desktop validates it on load).

## Templates (`templates/`)

Taken from a working report and already in house style. Copy, then replace `{{...}}` placeholders and set
`name` and `position`:

| File | visualType | Placeholders |
|---|---|---|
| `page.json` | page | `{{PAGE_NAME}}` |
| `title-bar.textbox.json` | textbox | `{{REPORT_TITLE}}`, `{{PAGE_NAME}}` — position stays x0 y0 w1600 h70 |
| `kpi-card.json` | cardVisual | `{{MEASURE_1}}` |
| `kpi-card-rag.json` | cardVisual | `{{MEASURE_1}}` value, `{{MEASURE_2}}` its `… RAG Colour` measure |
| `slicer-dropdown.json` | slicer | `{{TABLE_1}}[{{COLUMN_1}}]`; edit header text literal |
| `bar-chart.json` | clusteredBarChart | category `{{TABLE_1}}[{{COLUMN_1}}]`, value `{{MEASURE_1}}` |
| `column-chart.json` | columnChart | categories/series + measures, see file |
| `line-chart.json` | lineChart | axis `{{TABLE_1}}[{{COLUMN_1}}]`, value `{{MEASURE_1}}` |
| `waterfall-chart.json` | waterfallChart | see file |
| `donut-chart.json` | donutChart | see file |
| `matrix.json` | pivotTable | rows/values, see file |

Every `{{TABLE_n}}`/`{{COLUMN_n}}`/`{{MEASURE_n}}` appears in `Entity`/`Property` **and** in `queryRef`
(`Table.Field`) and `nativeQueryRef` (`Field`) — replace all of them. Measures always use entity
`_Measures`.

## visual.json anatomy

```jsonc
{
  "$schema": ".../visualContainer/<ver>/schema.json",   // keep the version used by sibling visuals
  "name": "<visualId>",
  "position": { "x": 10, "y": 85, "z": 1000, "width": 380, "height": 130, "tabOrder": 1000 },
  "visual": {
    "visualType": "cardVisual",
    "query": { "queryState": { "<Role>": { "projections": [ /* field bindings */ ] } } },
    "objects": { /* formatting of the visual itself: axes, dataPoint, labels, value */ },
    "visualContainerObjects": { /* the box: background, border, dropShadow, title */ }
  }
}
```

**Roles by type:** cardVisual `Data`; slicer `Values`; bar/column/line `Category` + `Y` (+ `Series`);
donut `Category` + `Y`; pivotTable `Rows` + `Values` (+ `Columns`); waterfall `Category` + `Y` (+ `Breakdown`).

**Bindings:**
```json
{ "field": { "Measure": { "Expression": { "SourceRef": { "Entity": "_Measures" } }, "Property": "Total Income (£m)" } },
  "queryRef": "_Measures.Total Income (£m)", "nativeQueryRef": "Total Income (£m)" }
{ "field": { "Column": { "Expression": { "SourceRef": { "Entity": "dim_trust" } }, "Property": "sector" } },
  "queryRef": "dim_trust.sector", "nativeQueryRef": "sector", "active": true }
```

**Literal encoding** inside `{ "expr": { "Literal": { "Value": ... } } }`:
strings and colours are single-quoted inside the JSON string (`"'#003087'"`, `"'Dropdown'"`), numbers take
a `D` suffix (`"6D"`, `"0D"`), booleans are bare (`"true"`). `labelDisplayUnits` `"1D"` = None.

**Measure-driven colour** (RAG card background) — replace the Literal with a Measure:
```json
"color": { "solid": { "color": { "expr": { "Measure": {
  "Expression": { "SourceRef": { "Entity": "_Measures" } }, "Property": "Current Ratio RAG Colour" } } } } }
```

**Custom container title:**
```json
"title": [{ "properties": {
  "show": { "expr": { "Literal": { "Value": "true" } } },
  "text": { "expr": { "Literal": { "Value": "'Total income by sector (£m)'" } } } } }]
```
(goes in `visualContainerObjects`).

**Alt text** (also in `visualContainerObjects`; if Desktop doesn't show it, set it once in Desktop under
Format → General → Alt text and copy the JSON it writes):
```json
"general": [{ "properties": {
  "altText": { "expr": { "Literal": { "Value": "'Bar chart of total income by sector, 2023/24; acute trusts are largest.'" } } } } }]
```

**Ordering:** title bar `z` 1 / `tabOrder` 1; data visuals `z` 1000, `tabOrder` from 1000 upward in
reading order (left→right, top→bottom).

## Restyling many visuals at once

For "make every visual look like X", "remove the hard-coded colours" or "change all titles to 14 pt",
use the restyle script rather than editing visual files one by one:
```
python -X utf8 <this skill's folder>/scripts/restyle.py "<Name.Report>" --preset house|modern-soft|ibcs     [--strip] [--set border.color=#C8C6C4 --set title.fontSize=14] [--page "Page"] [--types cardVisual]
```
- It is a **dry run** by default: it lists every property it would change. Show that list to the user and
  get approval, then re-run with `--apply`, which zips the whole `.Report` folder to
  `<Name.Report>.restyle-backup-<time>.zip` first (keep that zip out of Git, or delete it once the user
  is happy).
- `--strip` removes literal colours and font families so the theme drives them. Colours bound to a
  measure (RAG) are never touched; nor are text boxes, the title bar, shapes, images and buttons.
- Re-running the same command afterwards must report 0 changes. Then run the validator.

## Always validate

```
python <this skill's folder>/scripts/validate_pbir.py "<path to Name.Report>" [--page "Page Name"]
```

It finds the sibling `.SemanticModel` automatically and reports ERRORs (bad JSON, name/folder mismatch,
`pages.json` drift, off-page or overlapping visuals, fields missing from the model) and WARNs (off-grid,
inside margin, pre-scaled measures without `labelDisplayUnits`, more than 8 data visuals). Fix every ERROR
before handing back; on Windows add `-X utf8` if `£` prints garbled.
