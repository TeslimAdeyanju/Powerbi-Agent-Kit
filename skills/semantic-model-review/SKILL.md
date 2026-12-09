---
name: semantic-model-review
description: Review a Power BI semantic model before building any report — produce a model map (table classes, relationships, grain, date fields, measures, sources), flag structural and data-quality risks, and list gaps between the report requirements and the model. Use at the start of any new report or page, when asked to audit or document a model, or when a requirement may not be supported by the model.
---

# Semantic model review

Run this **before** designing visuals. Its output decides whether the page can be built as asked.
This skill is read-only: it proposes changes, it never makes them.

## 1. Structural map (always)

```
python -X utf8 <this skill's folder>/scripts/model_map.py "<path to Name.SemanticModel>" --out <project>/docs/model_map.md
```

It reads the TMDL and writes a Markdown map: each table classified as fact / dimension / bridge / measures
table / calculation group / disconnected, column and measure counts, date-like columns, storage mode and
connector, every relationship (cardinality, cross-filter, active), and structural risks (disconnected
tables, inactive or bidirectional relationships, many-to-many, facts with no date dimension, numeric
measures without a format string).

The classification is a heuristic from relationships — **confirm it**, and correct the map by hand where a
table is, for example, a disconnected selector on purpose.

## 2. Grain and data quality (needs a query)

The TMDL cannot tell you grain or data quality. For each fact table, state the expected grain (e.g. "one
row per trust per financial year") and verify it with a query, using whichever is available:
the Power BI MCP server (`powerbi-authoring`), DAX query view in Desktop, or the source database.

```dax
// Grain check: should return no rows
EVALUATE
FILTER(
    SUMMARIZECOLUMNS( fact[key1], fact[key2], "Rows", COUNTROWS( fact ) ),
    [Rows] > 1
)

// Orphans: fact keys with no dimension row (should return no rows)
EVALUATE EXCEPT( DISTINCT( fact[key] ), DISTINCT( dim[key] ) )

// Duplicate keys on the one side (should return no rows)
EVALUATE FILTER( SUMMARIZECOLUMNS( dim[key], "Rows", COUNTROWS( dim ) ), [Rows] > 1 )
```
If no query route exists, list these as checks the user must run — never report them as passed.

## 3. Requirements gap analysis

Compare the project brief (see `report-requirements`) with the map. For each required KPI, dimension,
time comparison and filter, mark **Supported** (name the measure/column), **Derivable** (new measure on
existing columns — give the definition), or **Missing** (needs a new table, column or relationship).

For anything Missing, ask the questions that decide the design before proposing it — e.g. for targets:
at what grain (product, cost centre, entity), what period (month, quarter, year), annual or phased,
one version or scenarios, where they come from. Then propose: table design, keys, relationship to the
existing dimension(s), and measures. **Do not implement until the user approves.**

## Output

1. `docs/model_map.md` (generated, then corrected).
2. A short gap table: requirement → status → proposal.
3. A list of questions for the user, and of data checks still to run.
