---
name: powerbi-brand-design-system
description: Create a client- or project-specific Power BI design system from approved brand inputs (colours, fonts, style guide, logo, screenshots) — theme JSON (light and optionally dark), measured WCAG contrast and colour-blind report, and a short design-system.md that overrides the house defaults. Use when starting work for a new client or brand, when asked for a theme, palette or design system, or when a theme fails accessibility checks.
---

# Brand design system for Power BI

The house rules in `dashboard-design` are the default. A brand design system changes only what the brand
dictates (colours, font, title-bar style, sometimes spacing) and keeps everything else.

## Inputs — ask, never invent

- Brand colours (hex/RGB), with which is primary. If only a logo or screenshot is given, read colours
  from it and **confirm them with the user** before using them.
- Font family (and whether it is installed on viewers' machines — otherwise fall back to Segoe UI).
- Style guide rules that affect reports (logo placement, title style, forbidden colours).
- Status colours: keep the house RAG (good `#009639`, amber `#FFB81C`, bad `#DA291C`) unless the client
  has its own. Never reuse a brand colour as a status colour without the user's confirmation.
- Light only, or light and dark.
- Accessibility standard: WCAG 2.1 AA unless the client says otherwise.

## Propose colours from a brand source (optional)

```
python -X utf8 <this skill's folder>/scripts/extract_brand.py <brand.pptx | .potx | .thmx | .css | .html | .svg | https://…>
```

An Office theme (`.pptx`/`.potx`/`.thmx`) is the most reliable source: it is the company's own declared
palette and fonts. CSS/HTML/SVG/websites give colours ranked by frequency. The output is a **proposal** —
show it to the user and get the colours confirmed before building anything.

## Build and check

```
python -X utf8 <this skill's folder>/scripts/theme_tools.py build --name "<Client> Finance" \
    --primary "#......" [--secondary "#......"] [--accent "#......" ...] [--font "Segoe UI"] \
    [--good ... --neutral ... --bad ...] [--dark] [--ibcs] [--level AA|AAA] --out design/theme.json
python -X utf8 <this skill's folder>/scripts/theme_tools.py check design/theme.json --out design/contrast-report.md
python -X utf8 <this skill's folder>/scripts/theme_tools.py validate design/theme.json
python -X utf8 <this skill's folder>/scripts/theme_tools.py preview design/theme.json --out design/theme-preview.html
```

- `--ibcs` builds scenario notation for actual/plan/forecast reporting (actuals dark, prior year grey;
  the brand stays in titles and chrome). `--level AAA` raises text sizes and contrast targets for
  low-vision audiences; pass the same `--level` to `check`.
- `validate` checks the theme against Microsoft's official theme JSON schema (needs `pip install
  jsonschema`; downloads and caches the schema once). The schema allows extra properties, so a pass
  means "well-formed", not "every property name is right" — still import it once in Desktop.
- `preview` writes an HTML page: the palette as seen with normal vision and three colour-vision
  deficiencies, text samples on each background, status colours and contrast badges. Show it to the
  user with the contrast report when asking for approval.

- `build` maps brand colours to `dataColors` first, then fills remaining series from the colour-blind-safe
  Okabe–Ito set (colours that pass contrast first, and none that look like a brand colour). It reports
  which series are filled — tell the user these are not brand colours.
- `check` measures every critical pair: body text, text classes, title-bar text on primary, each data
  colour as a chart mark (3:1), status colours as marks and as backgrounds, plus colour-blind separation
  of the first six series. Failing pairs get a hue-preserving suggested fix.
- Resolve every Fail: swap to the suggested fix (with the user's agreement for brand colours), move the
  colour later in `dataColors`, or record a mitigation (data labels, outlines, never as text).
- Microsoft's theme reference: https://learn.microsoft.com/power-bi/create-reports/desktop-report-themes.
  `name` is required; Desktop validates the rest on import — tell the user to import and look once.

## design-system.md (keep it short — overrides only)

```markdown
# Design system - <Client>
Status: draft | approved (date, by)
Base: house `dashboard-design` rules apply unless overridden below.

## Colour roles
| Role | Colour | Notes |   (primary, secondary, page bg, card bg, text, secondary text, border,
                              good, amber, bad, informational, series 1-8)
## Typography            font family + fallback; any size changes from the house scale
## Title bar             colour, text colour (with measured contrast), logo yes/no and where
## Overrides             anything else that differs from the house rules, with the reason
## Accessibility         link to contrast-report.md; mitigations for any accepted Fail
## Open questions
```

## Outputs (in `design/` next to the project's `.pbip`)

`theme.json`, optional `theme-dark.json`, `contrast-report.md`, `theme-preview.html`, `design-system.md`. None are used by the
report until the user approves them; the builder then registers the theme in the report.
