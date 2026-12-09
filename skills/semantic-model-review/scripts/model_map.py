"""Produce a Markdown model map from a PBIP semantic model's TMDL files (no Power BI Desktop needed).

Usage:
    python model_map.py <path/to/Name.SemanticModel> [--out model_map.md]

Reports, per table: a classification (fact, dimension, measures table, calculation group, disconnected),
column count, date-like columns, measure count, storage mode and connector; then every relationship
(from many-side to one-side, active flag, cross-filter direction) and structural risks:
tables with no relationships, inactive or bidirectional relationships, many-to-many cardinality,
measures with no format string, and fact tables that never reach a date/period dimension.

It reads structure only. Grain, keys' uniqueness, orphans and duplicates need a data query
(Power BI MCP server, DAX query view, or the source database) and are left as checks to run.
Standard library only.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

NAME = r"('(?:[^']|'')+'|[^\s=:]+)"
CONNECTORS = ["Sql.Database", "Sql.Databases", "MySQL.Database", "PostgreSQL.Database", "Odbc.DataSource",
              "Csv.Document", "Excel.Workbook", "SharePoint.Files", "SharePoint.Contents", "Web.Contents",
              "Json.Document", "AzureStorage", "Lakehouse.Contents", "Fabric.Warehouse", "PowerPlatform.Dataflows",
              "Snowflake.Databases", "GoogleBigQuery.Database", "Databricks.Catalogs", "DatabricksMultiCloud"]
DATE_HINT = re.compile(r"date|year|month|period|quarter|week|_fy$|^fy", re.IGNORECASE)
AMOUNT_HINT = re.compile(r"_000s$|amount|value|surplus|deficit|cost|income|total", re.IGNORECASE)
TEXT_MEASURE_HINT = re.compile(r"(RAG|Colou?r|Label|Title|Selected \w+|Icon|SVG)$", re.IGNORECASE)


def date_like(col: str, dtype: str | None) -> bool:
    return dtype in ("dateTime", "date") or (bool(DATE_HINT.search(col)) and not AMOUNT_HINT.search(col))


def unquote(s: str) -> str:
    s = s.strip()
    return s[1:-1].replace("''", "'") if len(s) >= 2 and s[0] == s[-1] == "'" else s


def split_ref(ref: str) -> tuple[str, str]:
    """'table'.'column' / table.column -> (table, column)."""
    m = re.match(rf"^{NAME}\.{NAME}$", ref.strip())
    return (unquote(m.group(1)), unquote(m.group(2))) if m else (ref, "")


def parse_tables(tables_dir: Path) -> dict:
    tables = {}
    for tmdl in sorted(tables_dir.glob("*.tmdl")):
        t = None
        current = None  # (kind, name) of the object whose properties we're reading
        for raw in tmdl.read_text(encoding="utf-8-sig").splitlines():
            m = re.match(rf"^table\s+{NAME}", raw)
            if m:
                t = {"name": unquote(m.group(1)), "columns": {}, "measures": {}, "partitions": [],
                     "calc_group": False, "file": tmdl.name}
                tables[t["name"]] = t
                continue
            if t is None:
                continue
            m = re.match(rf"^\t(column|measure|partition|calculationGroup)\b\s*{NAME}?", raw)
            if m:
                kind, name = m.group(1), unquote(m.group(2) or "")
                if kind == "column":
                    t["columns"][name] = {"dataType": None, "calculated": "=" in raw.split(name, 1)[-1]}
                elif kind == "measure":
                    t["measures"][name] = {"formatString": None}
                elif kind == "partition":
                    ptype = raw.split("=", 1)[1].strip() if "=" in raw else ""
                    t["partitions"].append({"name": name, "type": ptype, "mode": None, "connectors": set()})
                else:
                    t["calc_group"] = True
                current = (kind, name)
                continue
            if current is None:
                continue
            kind, name = current
            stripped = raw.strip()
            if kind == "column" and stripped.startswith("dataType:"):
                t["columns"][name]["dataType"] = stripped.split(":", 1)[1].strip()
            elif kind == "measure" and stripped.startswith("formatString:"):
                t["measures"][name]["formatString"] = stripped.split(":", 1)[1].strip()
            elif kind == "partition":
                part = t["partitions"][-1]
                if stripped.startswith("mode:"):
                    part["mode"] = stripped.split(":", 1)[1].strip()
                for c in CONNECTORS:
                    if c + "(" in stripped:
                        part["connectors"].add(c)
    return tables


def parse_relationships(path: Path) -> list[dict]:
    rels, cur = [], None
    if not path.exists():
        return rels
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        m = re.match(rf"^relationship\s+{NAME}", raw)
        if m:
            cur = {"name": unquote(m.group(1)), "isActive": True, "crossFilter": "oneDirection",
                   "fromCardinality": "many", "toCardinality": "one"}
            rels.append(cur)
            continue
        if cur is None or not raw.startswith("\t"):
            continue
        key, _, val = raw.strip().partition(":")
        val = val.strip()
        if key == "fromColumn":
            cur["from"] = split_ref(val)
        elif key == "toColumn":
            cur["to"] = split_ref(val)
        elif key == "isActive":
            cur["isActive"] = val.lower() != "false"
        elif key == "crossFilteringBehavior":
            cur["crossFilter"] = val
        elif key in ("fromCardinality", "toCardinality"):
            cur[key] = val
    return rels


def classify(t: dict, many_side: set, one_side: set) -> str:
    if t["calc_group"]:
        return "calculation group"
    real_cols = [c for c in t["columns"] if c and "placeholder" not in c.lower()]
    if t["measures"] and len(real_cols) <= 1 and t["name"] not in many_side | one_side:
        return "measures table"
    if t["name"] in many_side and t["name"] not in one_side:
        return "fact"
    if t["name"] in one_side and t["name"] not in many_side:
        return "dimension"
    if t["name"] in one_side and t["name"] in many_side:
        return "dimension / bridge (both sides)"
    return "disconnected (selector, parameter or orphan)"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("model", type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()

    definition = args.model / "definition"
    if not (definition / "tables").is_dir():
        print(f"ERROR: {definition / 'tables'} not found - is this a TMDL-format .SemanticModel folder?")
        return 1
    tables = parse_tables(definition / "tables")
    rels = parse_relationships(definition / "relationships.tmdl")

    many_side, one_side = set(), set()
    neighbours = defaultdict(set)
    for r in rels:
        if "from" not in r or "to" not in r:
            continue
        many_side.add(r["from"][0])
        one_side.add(r["to"][0])
        neighbours[r["from"][0]].add(r["to"][0])
    roles = {name: classify(t, many_side, one_side) for name, t in tables.items()}

    out = ["# Semantic model map", "", f"Source: `{args.model}` (structure only, read from TMDL)", "",
           "## Tables", "",
           "| Table | Class | Columns | Date-like columns | Measures | Storage | Source |",
           "|---|---|---|---|---|---|---|"]
    order = {"fact": 0, "dimension": 1, "dimension / bridge (both sides)": 2, "measures table": 3,
             "calculation group": 4}
    for name in sorted(tables, key=lambda n: (order.get(roles[n], 5), n)):
        t = tables[name]
        dates = [c for c, meta in t["columns"].items() if date_like(c, meta["dataType"])]
        modes = sorted({p["mode"] or "-" for p in t["partitions"]}) or ["-"]
        conns = sorted({c for p in t["partitions"] for c in p["connectors"]}
                       | {p["type"] for p in t["partitions"] if p["type"] == "calculated"}) or ["-"]
        out.append(f"| `{name}` | {roles[name]} | {len(t['columns'])} | {', '.join(dates) or '-'} | "
                   f"{len(t['measures'])} | {', '.join(modes)} | {', '.join(conns)} |")

    out += ["", "## Relationships", "", "| From (many) | To (one) | Cardinality | Cross-filter | Active |",
            "|---|---|---|---|---|"]
    for r in rels:
        if "from" not in r or "to" not in r:
            continue
        out.append(f"| `{r['from'][0]}[{r['from'][1]}]` | `{r['to'][0]}[{r['to'][1]}]` | "
                   f"{r['fromCardinality']}:{r['toCardinality']} | {r['crossFilter']} | "
                   f"{'yes' if r['isActive'] else '**no**'} |")

    risks = []
    for name, role in roles.items():
        if role.startswith("disconnected"):
            risks.append(f"`{name}` has no relationships - confirm it is an intended selector/parameter table.")
    for r in rels:
        if not r["isActive"]:
            risks.append(f"Inactive relationship `{r['name']}` - only used via USERELATIONSHIP; check measures do.")
        if r["crossFilter"].lower().startswith("both"):
            risks.append(f"Bidirectional filter on `{r['name']}` - ambiguity and performance risk.")
        if r["fromCardinality"] == "many" and r["toCardinality"] == "many":
            risks.append(f"Many-to-many relationship `{r['name']}` - confirm the grain mismatch is intended.")
    date_dims = {n for n, t in tables.items() if roles[n].startswith("dimension")
                 and any(date_like(c, meta["dataType"]) for c, meta in t["columns"].items())}
    for name, role in roles.items():
        if role == "fact" and date_dims and not (neighbours[name] & date_dims):
            risks.append(f"Fact `{name}` is not related to any date/period dimension - time slicers won't filter it.")
    unformatted = [f"{t}[{m}]" for t, tb in tables.items() for m, meta in tb["measures"].items()
                   if not meta["formatString"] and not TEXT_MEASURE_HINT.search(m)]
    if unformatted:
        risks.append(f"{len(unformatted)} measure(s) without a formatString, e.g. "
                     + ", ".join(f"`{u}`" for u in unformatted[:5]))
    out += ["", "## Structural risks", ""] + ([f"- {r}" for r in risks] or ["- None found in the TMDL."])
    out += ["", "## Still to check against the data (needs a query)", "",
            "- Grain of each fact table: confirm the key combination is unique.",
            "- One-side keys are unique and non-blank in every dimension.",
            "- Orphans: fact keys with no matching dimension row.",
            "- Duplicate rows and unexpected blanks in key columns.",
            "- Headline totals reconcile to a trusted control total."]

    text = "\n".join(out) + "\n"
    if args.out:
        args.out.write_text(text, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
