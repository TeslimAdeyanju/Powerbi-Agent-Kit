"""Restyle every visual in a PBIP report (PBIR format) in one go - container look, titles, hard-coded colours.

Usage:
    python restyle.py <path/to/Name.Report> [--preset house|modern-soft|ibcs] [--strip]
                      [--set obj.prop=value ...] [--page <displayName>] [--types cardVisual,lineChart]
                      [--apply]

Without --apply nothing is written: the script lists every change it would make (a dry run).
With --apply it first zips the whole .Report folder to <Name.Report>.restyle-backup-<time>.zip next to it.

  --preset   house        white card, 1 px #E8EDEE border, 6 px corners, 12 pt titles; a soft shadow on
                          KPI cards only (the dashboard-design container rules)
             modern-soft  white card, no border, 12 px corners, soft shadow, 12 pt titles
             ibcs         white, no border, square corners, no shadow, 11 pt titles (pair it with an
                          IBCS theme from theme_tools.py: greys for actuals, hatching for plan)
  --strip    remove hard-coded (literal) colours and font families from visuals so the theme drives
             them; colours bound to a measure (RAG) are always kept
  --set      any container property, e.g. --set border.color=#C8C6C4 --set title.fontSize=14
             --set dropShadow.show=false  (values: #hex, true/false, numbers, otherwise text)

Only data visuals and slicers are changed. Text boxes (incl. the title bar), shapes, images, buttons and
groups are left alone, and so is any colour that comes from a measure. Close Power BI Desktop first.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from datetime import datetime
from pathlib import Path

SKIP_TYPES = {"textbox", "shape", "basicShape", "image", "actionButton", "group"}
COLOUR_PROPS = {"color", "fontColor", "fill", "fillColor", "backColor", "labelColor", "titleColor",
                "strokeColor", "outlineColor", "dataColor", "defaultColor"}
FONT_PROPS = {"fontFamily"}

PRESETS: dict[str, dict[str, dict[str, object]]] = {
    "house": {
        "background": {"show": True, "color": "#FFFFFF", "transparency": 0},
        "border": {"show": True, "color": "#E8EDEE", "radius": 6},
        "dropShadow": {"show": False},
        "title": {"show": True, "fontSize": 12},
    },
    "modern-soft": {
        "background": {"show": True, "color": "#FFFFFF", "transparency": 0},
        "border": {"show": False, "radius": 12},
        "dropShadow": {"show": True, "color": "#000000", "transparency": 88, "position": "Outer",
                       "preset": "Bottom"},
        "title": {"show": True, "fontSize": 12},
    },
    "ibcs": {
        "background": {"show": True, "color": "#FFFFFF", "transparency": 0},
        "border": {"show": False, "radius": 0},
        "dropShadow": {"show": False},
        "title": {"show": True, "fontSize": 11, "bold": False},
    },
}


# per-visual-type additions on top of a preset
TYPE_OVERRIDES: dict[str, dict[str, dict[str, dict[str, object]]]] = {
    "house": {
        "cardVisual": {"dropShadow": {"show": True, "color": "#000000", "transparency": 88, "shadowBlur": 8}},
        "card": {"dropShadow": {"show": True, "color": "#000000", "transparency": 88, "shadowBlur": 8}},
    },
}


def lit(value: object) -> dict:
    """Python value -> PBIR literal expression (colours become a solid fill)."""
    if isinstance(value, bool):
        return {"expr": {"Literal": {"Value": "true" if value else "false"}}}
    if isinstance(value, (int, float)):
        return {"expr": {"Literal": {"Value": f"{value:g}D"}}}
    s = str(value)
    if re.fullmatch(r"#[0-9A-Fa-f]{6}", s):
        return {"solid": {"color": {"expr": {"Literal": {"Value": f"'{s.upper()}'"}}}}}
    return {"expr": {"Literal": {"Value": "'" + s.replace("'", "''") + "'"}}}


def parse_value(text: str) -> object:
    if text.lower() in ("true", "false"):
        return text.lower() == "true"
    try:
        return float(text) if "." in text else int(text)
    except ValueError:
        return text


def show(node) -> str:
    """Short human form of a property value for the change list."""
    try:
        expr = node["solid"]["color"]["expr"] if "solid" in node else node["expr"]
    except (KeyError, TypeError):
        return json.dumps(node)[:40]
    if "Literal" in expr:
        return expr["Literal"]["Value"].strip("'")
    if "Measure" in expr:
        return f"[{expr['Measure'].get('Property', '?')}]"
    return json.dumps(expr)[:40]


def is_literal(node) -> bool:
    s = json.dumps(node)
    return '"Literal"' in s and '"Measure"' not in s and '"Aggregation"' not in s and '"Column"' not in s


def set_container(v: dict, obj: str, prop: str, value: object, changes: list[str]) -> None:
    vco = v.setdefault("visual", {}).setdefault("visualContainerObjects", {})
    entries = vco.setdefault(obj, [])
    if not entries:
        entries.append({"properties": {}})
    props = entries[0].setdefault("properties", {})
    new = lit(value)
    old = props.get(prop)
    if old is not None and not is_literal(old):
        return  # bound to a measure or field - leave it
    if old != new:
        changes.append(f"{obj}.{prop}: {show(old) if old is not None else '(unset)'} -> {show(new)}")
        props[prop] = new


def strip_literals(v: dict, changes: list[str], keep: dict[str, dict[str, object]]) -> None:
    """Remove literal colours/fonts, except container properties the preset or --set will define."""
    vis = v.get("visual", {})
    for section in ("objects", "visualContainerObjects"):
        for obj, entries in list(vis.get(section, {}).items()):
            if section == "visualContainerObjects" and obj == "background":
                continue  # the card background is layout, not data colour
            for entry in entries:
                props = entry.get("properties", {})
                for prop in list(props):
                    if section == "visualContainerObjects" and prop in keep.get(obj, {}):
                        continue
                    if prop in COLOUR_PROPS | FONT_PROPS and is_literal(props[prop]):
                        changes.append(f"{obj}.{prop}: {show(props[prop])} -> (theme)")
                        del props[prop]
            vis[section][obj] = [e for e in entries if e.get("properties")]
            if not vis[section][obj]:
                del vis[section][obj]


def backup(report: Path) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = report.with_name(f"{report.name}.restyle-backup-{stamp}.zip")
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for f in report.rglob("*"):
            if f.is_file():
                z.write(f, f.relative_to(report.parent))
    return dest


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("report", type=Path)
    ap.add_argument("--preset", choices=sorted(PRESETS))
    ap.add_argument("--strip", action="store_true", help="remove literal colours/fonts so the theme drives them")
    ap.add_argument("--set", action="append", default=[], metavar="obj.prop=value")
    ap.add_argument("--page", help="only this page (displayName)")
    ap.add_argument("--types", help="only these visual types, comma-separated")
    ap.add_argument("--apply", action="store_true", help="write the changes (after a zip backup)")
    a = ap.parse_args()

    pages_dir = a.report / "definition" / "pages"
    if not pages_dir.is_dir():
        print(f"ERROR: {pages_dir} not found - is this a PBIR-format .Report folder?")
        return 1
    if not (a.preset or a.strip or a.set):
        print("Nothing to do: give --preset, --strip and/or --set.")
        return 2

    wanted: dict[str, dict[str, object]] = {o: dict(p) for o, p in PRESETS.get(a.preset, {}).items()}
    for item in a.set:
        m = re.fullmatch(r"(\w+)\.(\w+)=(.*)", item)
        if not m:
            print(f"ERROR: --set '{item}' is not obj.prop=value")
            return 2
        wanted.setdefault(m.group(1), {})[m.group(2)] = parse_value(m.group(3))
    types = {t.strip() for t in (a.types or "").split(",") if t.strip()}

    edits: list[tuple[Path, dict]] = []
    total = 0
    for page_dir in sorted(p for p in pages_dir.iterdir() if p.is_dir()):
        page = json.loads((page_dir / "page.json").read_text(encoding="utf-8-sig"))
        label = page.get("displayName", page_dir.name)
        if a.page and label != a.page:
            continue
        for vfile in sorted(page_dir.glob("visuals/*/visual.json")):
            v = json.loads(vfile.read_text(encoding="utf-8-sig"))
            vtype = v.get("visual", {}).get("visualType", "group")
            if vtype in SKIP_TYPES or (types and vtype not in types):
                continue
            changes: list[str] = []
            want = {o: dict(p) for o, p in wanted.items()}
            for obj, props in TYPE_OVERRIDES.get(a.preset, {}).get(vtype, {}).items():
                want.setdefault(obj, {}).update(props)
            for item in a.set:  # --set always wins over the preset and type overrides
                m = re.fullmatch(r"(\w+)\.(\w+)=(.*)", item)
                want.setdefault(m.group(1), {})[m.group(2)] = parse_value(m.group(3))
            if a.strip:
                strip_literals(v, changes, want)
            for obj, props in want.items():
                for prop, value in props.items():
                    set_container(v, obj, prop, value, changes)
            if changes:
                total += len(changes)
                print(f"[{label}] {vtype} {vfile.parent.name}")
                for c in changes:
                    print(f"    {c}")
                edits.append((vfile, v))

    print(f"\n{len(edits)} visual(s), {total} change(s)")
    if not edits:
        return 0
    if not a.apply:
        print("Dry run - nothing written. Re-run with --apply to write (a zip backup is made first).")
        return 0
    dest = backup(a.report)
    for vfile, v in edits:
        vfile.write_text(json.dumps(v, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Backup: {dest}\nWritten. Run validate_pbir.py, then reopen the .pbip in Power BI Desktop.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
