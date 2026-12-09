---
name: dax-conventions
description: House conventions for DAX measures in a Power BI semantic model edited as TMDL — the _Measures table, naming and unit suffixes, format strings, the RAG measure triple, distinct-count and slicer-label patterns, and how to add a measure to a .tmdl file safely. Use whenever adding, renaming or fixing a measure.
---

# DAX measure conventions

## Where measures live

- Every measure lives in the `_Measures` table (a blank calculated table with no data columns) — never in
  a fact table. In a PBIP project that is `<Name>.SemanticModel/definition/tables/_Measures.tmdl`; that file
  is what the report loads. If the project keeps a prose catalogue (e.g. `dax_measures.md`), update it in the
  same change.
- Renaming a measure breaks every visual bound to it: grep the `.Report` folder for the old name
  (`Property` and `queryRef`/`nativeQueryRef`) and update them, then run the validator.

## Naming

- Title Case, plain business words, spaces allowed: `Total Income (£m)`, `Pay % of Income`.
- The unit is part of the name: `(£m)`, `(£bn)`, `(£000s)` for money; `%` for percentages; no suffix for
  counts and ratios (`Total Trusts`, `Current Ratio`).
- Scale inside the measure (`DIVIDE(SUM(x_000s), 1000)` for £m) so visuals never rescale — and set
  `labelDisplayUnits` to None on axes (see `dashboard-design`).

## Format strings

| Kind | formatString |
|---|---|
| £ millions | `£#,0.0m;£-#,0.0m;£0.0m` |
| £ billions | `£#,0.00bn;£-#,0.00bn;£0.00bn` |
| £ thousands (shown as k) | `£#,0.0k;£-#,0.0k;£0.0k` |
| Percentage held as 0–100 | `0.0\%;-0.0\%;0.0\%` |
| Percentage-point change | `0.0\ pp;-0.0\ pp;0.0\ pp` |
| Ratio | `0.00` |
| Count | `#,0` (or `0`) |

## Patterns

**RAG triple** — one metric, one status, one colour, always with matching names:
```dax
Operating Surplus Margin % =
DIVIDE( SUM( fact[operating_surplus_000s] ), SUM( fact[total_income_000s] ) ) * 100

Operating Surplus RAG =
VAR _m = [Operating Surplus Margin %]
RETURN SWITCH( TRUE(), ISBLANK( _m ), "Grey", _m >= 0, "Green", _m >= -2, "Amber", "Red" )

Operating Surplus RAG Colour =
SWITCH( [Operating Surplus RAG], "Green", "#009639", "Amber", "#FFB81C", "Red", "#DA291C", "#E8EDEE" )
```
Document the thresholds in a comment. The colour measure a visual uses must belong to the metric it shows.

When the colour fills a **card background**, add a fourth measure for the text on it, driven by the same
status so text and background always change together (white passes on red and, for text of 18 pt or more,
on green; amber and grey need dark text):
```dax
Operating Surplus RAG Text Colour =
SWITCH( [Operating Surplus RAG], "Red", "#FFFFFF", "Green", "#FFFFFF", "#252423" )
```
Bind the card's value `fontColor` to it and set the value to 18 pt or more. The validator pairs the two
measures status by status and reports any pair below the WCAG target.

**Counting entities across periods** — count distinct keys, not rows, so multi-year selections don't
double-count:
```dax
Deficit Trusts = CALCULATE( DISTINCTCOUNT( fact[org_code] ), FILTER( fact, fact[operating_surplus_000s] < 0 ) )
Surplus Trusts = [Total Trusts] - [Deficit Trusts]
```

**Selection labels** for dynamic titles: `Selected Year = SELECTEDVALUE( dim_year[financial_year], "All Years" )`.

**Safe division:** always `DIVIDE( n, d )` (optionally with `BLANK()`), never `/`.

## Standards

- **Explicit measures only.** Visuals never use implicit aggregations of raw columns; set
  `summarizeBy: none` on numeric key/attribute columns so they can't be dragged in as sums.
- Use `VAR … RETURN` for any expression used twice and to make steps readable; name variables `_like_this`.
- Filter with Boolean conditions on columns (`CALCULATE( [m], dim[x] = "A" )`) rather than
  `FILTER( whole_table, … )`; use `FILTER` only when the condition needs a measure or several columns.
- Prefer measures over calculated columns; push row-level derivations to the source or Power Query.
- No bidirectional relationships unless documented in the model review; use `CROSSFILTER` inside the one
  measure that needs it.
- `USERELATIONSHIP` for role-playing dates (order date vs ship date) rather than duplicating tables.
- Before writing a measure, state: business definition, grain, expected filter context, data type
  (actual/budget/…), sign, format. Leave unresolved questions open — don't guess.

## Time intelligence

- Built-in functions (`TOTALYTD`, `SAMEPERIODLASTYEAR`, `DATEADD`) need a contiguous date table marked as
  the date table, related to the fact on a date column. Pass the fiscal year end:
  `TOTALYTD( [Income], 'Date'[Date], "31/3" )` (format follows the model's culture; `"3/31"` in en-US).
- Annual-grain models (one row per entity per financial year, no date table) can't use them. Use a
  sortable year index on the year dimension instead:
  ```dax
  Income Prior Year (£m) =
  VAR _idx = SELECTEDVALUE( dim_year[year_index] )
  RETURN CALCULATE( [Income (£m)], REMOVEFILTERS( dim_year ), dim_year[year_index] = _idx - 1 )
  ```
  Return BLANK at the first year rather than comparing to zero.
- Name comparisons consistently: `… PY`, `… YTD`, `… vs PY`, `… vs PY %`, `… vs Budget`.

## Adding a measure in TMDL

```
	measure 'Total Income (£m)' = DIVIDE( SUM( fact_kpis[total_income_000s] ), 1000 )
		formatString: £#,0.0m;£-#,0.0m;£0.0m
		lineageTag: <new GUID>
```
- One tab before `measure`, two before its properties. Quote names containing spaces or symbols with
  single quotes (double an embedded `'`).
- Multi-line expressions: put the expression on indented lines after `=`.
- Generate a fresh `lineageTag` per measure: `python -c "import uuid;print(uuid.uuid4())"`. Never copy one.
- Reference only tables/columns that exist in `tables/*.tmdl`.
