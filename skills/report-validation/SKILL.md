---
name: report-validation
description: Validate a Power BI report page after it is built or changed, and before handover or publishing — file/structure checks, visual and design checks, filter and interaction checks, financial logic and reconciliation, and the handover statement. Use after any build, when asked to "validate", "test", "review before publish" or "check this page", and before telling the user work is finished.
---

# Report validation

Run all four levels. Report each check as **Passed** (with evidence), **Failed** (with the fix), or
**Needs user** (can only be confirmed in Desktop or against data you can't query). Never mark a check
passed that you did not actually perform.

## 1. Structure (automated)

```
python -X utf8 <pbir-visuals skill folder>/scripts/validate_pbir.py "<Name.Report>" [--page "Page"]
```

Zero ERRORs required. Explain or fix every WARN. If the model changed, re-run
`semantic-model-review/scripts/model_map.py` and check no new structural risks appeared.

To check every report in a project at once (also what CI and the pre-commit hook run):
```
python -X utf8 <this skill's folder>/scripts/check_project.py [project root] [--style house] [--strict]
```

### Automate it (offer once per project; the user decides)

- **GitHub Action** — copy `templates/github-workflow-powerbi.yml` to
  `.github/workflows/powerbi-validate.yml`. It checks out the kit from GitHub and fails the pull request
  on any ERROR. It needs the kit pushed to GitHub (edit the `repository:` line if it lives elsewhere).
- **Pre-commit hook** — copy `templates/pre-commit-config.yaml` to `.pre-commit-config.yaml`, then
  `pip install pre-commit && pre-commit install`. Blocks a local commit that adds an ERROR; uses the
  copy of the kit in `~/.claude/skills`.

## 2. Design (read the JSON)

- Walk the `dashboard-design` review checklist for every visual on the page.
- Compare with the approved spec or reference screenshot: list each difference (position, visual type,
  colour, title, missing element) and whether it is intended.
- Titles and labels: units stated, non-actual data labelled, no placeholder `{{…}}` text left behind.

## 3. Behaviour (needs Desktop: list for the user, with what to look for)

- Slicers filter every visual they should, and none they shouldn't (check edit-interactions settings in
  the visual JSON where present).
- Cross-highlighting between visuals behaves as specified.
- Drill-through, bookmarks, buttons and navigation (if built) go to the right place and back.
- Tooltips show the right figures for the hovered point.
- Visuals render without errors at "All" selections and at the most granular selection.
- Blank / zero handling: no "(Blank)" categories, no divide-by-zero artefacts.

## 4. Financial logic (see `finance-reporting-rules`)

- Every measure on the page matches its written definition in the brief (numerator, denominator, sign,
  data type, period).
- Variances: favourable/adverse direction correct for income vs costs.
- Totals: ratios computed from summed components, not averaged; entity counts distinct across periods.
- Scaling and formats correct (£m / £bn / %, pp for ratio changes); no double scaling on axes.
- **Reconciliation:** pick at least one period and one entity, and compare the headline KPI to the agreed
  control total. Provide the DAX to run, e.g.
  ```dax
  EVALUATE
  CALCULATETABLE(
      ROW( "Total Income (£m)", [Total Income (£m)] ),
      dim_period[period] = "<period>"
  )
  ```
  and the source figure it should match. If you can't run it, it is **Needs user**.

## Handover (always this shape)

1. Changes made: every file, visual and measure (with definition).
2. Assumptions made, and where each should be confirmed.
3. Validation results: the four levels above, each check with its status.
4. Items requiring the user's validation, with how to check them.
5. Suggested improvements to the project `CLAUDE.md`, brief or kit skills.
6. Statement: "Built and structurally validated; **not complete until you have validated the figures and
   business logic.**"
