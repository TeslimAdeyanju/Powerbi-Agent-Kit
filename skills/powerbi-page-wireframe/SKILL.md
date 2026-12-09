---
name: powerbi-page-wireframe
description: Design a Power BI report page before it is built — a page-layout JSON (the single source the builder implements), an SVG/PNG wireframe for approval, and a Markdown layout table listing every visual's position, fields, filters, interactions and purpose. Use when planning a new page, redesigning one, or turning a sketch, screenshot or spec into a buildable layout.
---

# Page wireframe

Design on paper first; the builder only implements an approved layout.

## Inputs

The page's business questions and audience (from the brief), the KPI definitions, the fields and measures
available (model map), the design system (house `dashboard-design`, plus the project's
`design/design-system.md` if there is one), and any sketch, screenshot or reference report.
If the questions or KPIs aren't defined, stop and list what's missing — don't design around guesses.

## Steps

1. Choose visuals with the `dashboard-design` chart table — the simplest visual that answers each question,
   one question per visual, at most 8 data visuals.
2. Place them using the page anatomy and grid (title bar 0,0,1600×70; KPI row; two-column chart grid;
   detail table last). From a reference screenshot, map each element to the nearest native visual and grid
   slot, and list anything that would need bookmarks, custom visuals or SVG measures as **needs approval**.
3. Write `design/pages/<page-slug>.layout.json` — format in the script's docstring and
   `templates/example-page-layout.json` (extracted from a real, working page). Every visual has id, zone,
   type (PBIR `visualType`), x, y, w, h, title (with unit), fields (`[Measure]` or `table[column]`),
   filters, interactions, purpose, and status (`existing`, or `new measure needed: …`).
4. Render and check:
   ```
   python -X utf8 <this skill's folder>/scripts/wireframe.py design/pages/<slug>.layout.json \
       --theme <theme.json> --svg design/pages/<slug>.svg --md design/pages/<slug>.md
   ```
   Fix every ERROR (overlap, off-page). New-measure visuals draw with dashed borders.
   VS Code previews the SVG directly. For a PNG (e.g. to share), use headless Edge:
   ```
   msedge --headless=new --disable-gpu --hide-scrollbars --window-size=1600,900 \
       --user-data-dir=<temp folder> --screenshot=<slug>.png file:///<full path>/<slug>.svg
   ```
   Look at the rendered image yourself before presenting it.
5. Add to the `.md`: interactions in detail (slicers, cross-filter, drill-through, tooltips, bookmarks),
   number formats per visual, and open questions.

## Redesigning a page that already exists

Start from what is built, not from memory:
```
python -X utf8 <this skill's folder>/scripts/wireframe.py --report "<Name.Report>" --page "<Page name>"     --svg design/pages/<slug>-current.svg --md design/pages/<slug>-current.md     --emit-layout design/pages/<slug>.layout.json
```
The SVG shows the current page with numbered badges for the keyboard tab order (1, 2, 3 …) and a red
outline on every visual that fails a layout check (overlap, off-grid, margin, tab order out of reading
order). `--emit-layout` writes the page as a layout JSON — edit that into the redesign, re-render it, and
present "current" and "proposed" side by side.

## Approval

Present the wireframe image and the table. The user approves: purpose, layout, visual choice, fields and
measures, filters and interactions, formats, accessibility. Record "Status: approved (date)" at the top of
the `.md`. Changes after approval go back through the designer.
