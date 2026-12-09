---
name: dashboard-design
description: House design system for Power BI report pages — canvas and grid, page anatomy (title bar, slicer row, KPI row, chart grid), colour and theme, chart selection, number formatting, RAG status, and a review checklist. Use whenever designing, building, restyling or reviewing a Power BI page or visual.
---

# Power BI dashboard design system

These rules are the default for every report. A project's `design/design-system.md` (made with
`powerbi-brand-design-system`) or its `CLAUDE.md` can override them — read those first and apply their
overrides; otherwise apply these rules without asking.

## Canvas and grid

- Page: **1600 × 900**, `displayOption: FitToPage`, page background `#F3F2F1` (theme `backgroundLight`).
- Outer margin **10 px**; gutter between visuals **10 px**. Every visual's x, y, width and height is a
  multiple of 5.
- Usable width is 1580 (x 10 → 1590). Standard column splits:

| Columns | Widths (x positions) |
|---|---|
| 1 | 1580 (10) |
| 2 | 780 (10), 790 (800) |
| 3 | 520 (10), 520 (540), 520 (1070) |
| 4 (KPI cards) | 380 (10), 380 (400), 380 (790), 410 (1180) |

Nothing may extend past x 1590 or y 890. Visuals must not overlap (the title bar is the only full-bleed item).

## Page anatomy (top to bottom)

| Band | y | Height | Contents |
|---|---|---|---|
| Title bar | 0 | 70 | One full-width `textbox` (x 0, w 1600) with its **own** brand-colour background: report name (20 px bold, white) then page name (14 px, `#DEEFFF`), each prefixed with three spaces. Never a separate shape behind a textbox — the text renders outside the band. |
| Slicer row (optional) | 85 | 60 | Dropdown slicers, 220 wide, 10 apart, header text in Title Case ("Financial Year"). Only on pages where filtering changes the story; otherwise rely on sync'd slicers. |
| KPI row | 85 (or 165 under slicers) | 130 | 2–4 `cardVisual`s, one headline number each. |
| Chart grid | after KPI row + 20 | fill to 890 | Two columns by default; full-width row for trends over time. |

Order the page as a story: headline numbers → breakdown (what drives it) → trend (how it is moving) →
detail table (who/which). A page holds **at most 8 data visuals**; split into a second page instead.

## Visual container style (every data visual)

- Background white `#FFFFFF`, transparency 0.
- Border on, colour `#E8EDEE`, radius 6.
- KPI cards also get a drop shadow: black, blur 8, transparency 88.
- Gridlines off on both axes; axes on.
- Titles in sentence case and stating the question or measure plus unit, e.g. "Total income by sector (£m)".
- To bring a whole report into line with these rules (or the `modern-soft` / `ibcs` alternatives), use
  `pbir-visuals/scripts/restyle.py --preset house` — dry run first, then `--apply`.

## Colour

- Use the theme in `themes/` (`nhs.json` for NHS work, `neutral.json` otherwise). Copy it to
  `StaticResources/RegisteredResources/` and register it in `report.json` `themeCollection.customTheme`.
- Single-series charts use the primary brand colour (`dataColors[0]`), never the rainbow default.
- Colour encodes meaning, not decoration: highlight one series in the primary colour and grey the rest
  when comparing against a benchmark.
- Status colours are reserved for RAG: good `#009639`, neutral/amber `#FFB81C`, bad `#DA291C`, no data
  `#E8EDEE`. Do not use them for ordinary categories.
- Text on coloured backgrounds: white on the primary colour (11.9:1). For RAG backgrounds see below.

## Typography

Segoe UI family throughout (the Power BI default; no custom fonts).

| Element | Size | Weight / colour |
|---|---|---|
| Report title (title bar) | 20 px | Semibold, white |
| Page name (title bar) | 14 px | Regular, `#DEEFFF` |
| Visual title | 12–14 px | Semibold, `#252423` |
| KPI value | 28–32 px | Semibold; theme primary or dark text |
| KPI label / subtitle | 11–12 px | Regular, `#605E5C` |
| Axis labels, table body | 10–11 px | Regular, `#252423` / `#605E5C` |

Never below 9 px. At most three sizes in one visual.

## Accessibility (WCAG 2.1 AA)

- Contrast: normal text ≥ 4.5:1, large text (≥ 24 px, or ≥ 18.7 px bold) and chart marks ≥ 3:1.
  Measured for the NHS palette: white on `#003087` 11.9; `#0072CE` on white 4.9; `#ED8B00` 2.5,
  `#41B6E6` 2.3 and `#FFB81C` 1.7 on white — these three are fill colours only, never text.
- RAG backgrounds: amber → dark text `#252423` (9.0); red → **white** text (4.9; dark is only 3.2);
  green → white (3.9) or dark (4.0), which passes for large text only, so keep labels on green cards
  ≥ 18.7 px bold or move them off the coloured area.
- Never rely on colour alone: pair RAG colour with a status word, arrow (▲▼) or icon.
- Prefer a white card with a coloured status bar/indicator over a fully coloured card when the card
  carries small text.
- Set alt text on every data visual (states what it shows and the main takeaway), and keep `tabOrder`
  in reading order for keyboard and screen-reader users.

## Tables and matrices

- Use for look-up and detail, never as the headline. Place last on the page (bottom or right).
- Column headers in Title Case with units: "Income (£m)", "Margin %". Right-align numbers.
- Row subtotals and grand totals on for financial statements; off for rankings.
- At most 7 value columns; beyond that, split or use drill-through.
- Conditional formatting only for status (RAG) or a single data bar/heat column — not several at once.
- Default sort: largest absolute value first, or statement order for financial statements.

## Filters, slicers and navigation

- Slicers only for fields users genuinely change (period, segment, entity). Everything else in the
  filter pane, with the pane's filters locked or hidden if they define scope.
- Sync the period slicer across pages that share it; state the selection in the title bar or a
  subtitle measure (`Selected Year`) so screenshots carry their context.
- Navigation: page tabs are enough for ≤ 6 pages. Add buttons/bookmarks only when asked.
- Drill-through: one detail page per entity type (e.g. trust, cost centre), with a back button, and
  the drill-through field hidden from slicers. Only build when requested.
- Tooltips: default tooltips unless a report-page tooltip adds context the visual cannot show
  (e.g. prior year and variance). Tooltip pages 320 × 240.

## Titles and subtitles

- Visual titles state the measure and unit, plus the split: "Total income by sector (£m)".
- Use a subtitle for definitions or caveats ("Excludes impairments", "2021/22–2023/24 actuals").
- Label data that isn't actuals: "Budget", "Forecast", "Plan" must appear in the title or legend.

## Choosing the visual

| Question | Visual |
|---|---|
| One headline number | `cardVisual` |
| Compare categories (≥ 5, long labels) | `clusteredBarChart` (horizontal), sorted descending |
| Compare few categories or periods | `columnChart` / `clusteredColumnChart` |
| Trend over financial years / time | `lineChart`, full width or half width |
| Build-up from income to result | `waterfallChart` |
| Part-to-whole with ≤ 5 parts | `donutChart` (otherwise a bar chart) |
| Look-up of individual entities | `pivotTable` (matrix) with conditional formatting |
| Filters | `slicer` in Dropdown mode |

Avoid scatter charts of hundreds of entities on executive pages — use ranked bar charts by segment instead.
Avoid pie charts, 3-D, gauges and dual axes.

## Numbers and units

- Scale in the **measure**, not the visual: measures named `… (£m)` / `… (£bn)` / `… %` carry the format
  string. On any chart axis or data label bound to a pre-scaled measure set `labelDisplayUnits` to `1D`
  (None) — otherwise Desktop auto-scales again and shows labels like "£130Km".
- Never mix units (e.g. £000s and £m) in one visual.
- Percentages: one decimal place. Currency in £m: one decimal place.
- Negative numbers: minus sign (`-£1.2m`), not brackets, unless the project's statements use brackets —
  then use them consistently in tables only.
- Variances: always show **favourable / adverse** direction, not just sign. Colour favourable green,
  adverse red, and pair with ▲/▼. Remember a cost overspend is a positive number but adverse.
- Changes in a percentage are percentage points (`pp`), not %.
- Scale by magnitude of the page's headline figures: £bn for system totals, £m for entities, £000s only in
  detail tables.

## RAG status

- Every RAG indicator is a triple of measures: the metric (`X %`), its status (`X RAG` → "Green" / "Amber"
  / "Red" / "Grey"), and its colour (`X RAG Colour` → hex). See `dax-conventions`.
- A card's RAG colour must come from the **same metric the card displays**. Colouring a "Operating
  Surplus" card by a net-surplus RAG gives a misleading signal.
- Apply the colour via a measure-bound colour (see `pbir-visuals`) — to a status bar/indicator by
  preference, or to the card background with a matching `X RAG Text Colour` measure for the value text
  (white on red/green, dark on amber/grey) and the value at 18 pt or more (see `dax-conventions`).

## Review checklist (run before handing back)

- [ ] Title bar is a single full-width textbox with its own background, page name matches `displayName`.
- [ ] All visuals on the grid, inside 10–1590 × 0–890, no overlaps, gutters 10.
- [ ] Every value is a measure from `_Measures`; no implicit sums of raw columns.
- [ ] Pre-scaled measures have `labelDisplayUnits` = `1D` on axes.
- [ ] Single-series charts use the primary colour; RAG colours used only for status.
- [ ] RAG colour measure matches the displayed metric.
- [ ] Counts of entities across multiple periods use distinct counts.
- [ ] Bar charts sorted descending by value; titles state the unit.
- [ ] `z` / `tabOrder` follow reading order; slicer headers in Title Case.
- [ ] Text contrast meets the Accessibility table; RAG never shown by colour alone; alt text set.
- [ ] Variances say favourable/adverse; non-actual figures (budget, forecast) are labelled.
- [ ] Validator (`pbir-visuals/scripts/validate_pbir.py`) passes with no ERROR lines.
