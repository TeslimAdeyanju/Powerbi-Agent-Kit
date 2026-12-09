"""Validate a PBIP report folder (PBIR format) against the house design rules.

Usage:
    python validate_pbir.py <path/to/Name.Report> [--model <path/to/Name.SemanticModel>] [--page <displayName>]

Checks (ERROR = must fix, WARN = review):
  * every page.json / visual.json parses and its "name" equals its folder name
  * pages.json pageOrder matches the page folders
  * visuals sit inside the page and do not overlap
  * every Measure / Column a visual references exists in the semantic model's TMDL
  * charts bound to pre-scaled measures ((£m), (£bn), ...) set labelDisplayUnits on the value axis
  * positions are on the 5 px grid, inside the 10 px margin (title bar excepted)
  * at most 8 data visuals per page (or --style executive 6 / analytical 12 / operational 14)
  * text contrast (WCAG AA) of card values and text boxes against their container background, including
    backgrounds bound to a colour measure: every hex the measure can return (read from its DAX) is checked;
    when the text colour is also a measure driven by the same status (X RAG Text Colour), pairs are
    checked status by status, with the card's value font size deciding normal vs large text
  * tab order follows reading order; alt text on data visuals; fonts >= 8 pt (9 pt recommended);
    font families from the allowed list; no "Sum of"/"Count of" titles; no default page names;
    no visual with more than 6 hard-coded colours; drill-through pages have a back button;
    page-navigation buttons point at pages that exist

Exit code 1 when any ERROR is found. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PRESCALED = re.compile(r"\((?:£|\$|€)?\s*(?:m|bn|k)\)|£m|£bn", re.IGNORECASE)
NON_DATA = {"textbox", "shape", "basicShape", "image", "actionButton", "slicer", "group"}
CHART_AXIS_TYPES = {
    "clusteredBarChart", "clusteredColumnChart", "columnChart", "barChart", "lineChart",
    "areaChart", "stackedBarChart", "stackedColumnChart", "hundredPercentStackedBarChart",
    "hundredPercentStackedColumnChart", "lineClusteredColumnComboChart", "lineStackedColumnComboChart",
    "waterfallChart", "ribbonChart",
}

STYLE_CAPS = {"house": 8, "executive": 6, "analytical": 12, "operational": 14}
ALLOWED_FONTS = ("Segoe UI", "wf_segoe-ui", "helvetica", "arial", "sans-serif", "DIN", "Calibri")
HEXLIT = re.compile(r"#[0-9A-Fa-f]{6}\b")

THEME_FG = "#252423"  # text colour when a visual sets none: the report theme's foreground

errors: list[str] = []
warns: list[str] = []


def err(msg: str) -> None:
    errors.append(msg)


def warn(msg: str) -> None:
    warns.append(msg)


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception as exc:  # noqa: BLE001
        err(f"{path}: invalid JSON ({exc})")
        return None


def unquote(name: str) -> str:
    name = name.strip()
    if len(name) >= 2 and name[0] == name[-1] == "'":
        return name[1:-1].replace("''", "'")
    return name


MEASURE_HEX: dict[str, set[str]] = {}
MEASURE_EXPR: dict[str, str] = {}
STRLIT = re.compile(r'"((?:[^"]|"")*)"')


def switch_map(name: str):
    """For a measure written as SWITCH([Driver], "k1", "#hex1", ..., "#default"), return
    (driver, {k: hex}, default hex). Lets a text-colour and a background-colour measure driven by the same
    status be checked pair by pair (white only ever on red/green) instead of every text on every background."""
    m = re.match(r"\s*SWITCH\s*\(\s*\[([^\]]+)\]\s*,(.*)\)\s*$", MEASURE_EXPR.get(name, ""), re.S)
    if not m:
        return None
    vals = STRLIT.findall(m.group(2))
    if len(vals) < 2:
        return None
    default = vals[-1].upper() if len(vals) % 2 else None
    pairs = {vals[i]: vals[i + 1].upper() for i in range(0, len(vals) - 1, 2)}
    return m.group(1), pairs, default


def read_model(model_dir: Path) -> dict[str, dict[str, set[str]]]:
    """Return {table: {"columns": set, "measures": set}} from TMDL table files.
    Also records, per measure, the hex colours its expression can return (MEASURE_HEX)."""
    model: dict[str, dict[str, set[str]]] = {}
    tables_dir = model_dir / "definition" / "tables"
    name_pat = r"('(?:[^']|'')+'|[^\s=]+)"
    for tmdl in sorted(tables_dir.glob("*.tmdl")):
        table = None
        current_measure = None
        for line in tmdl.read_text(encoding="utf-8-sig").splitlines():
            m = re.match(rf"^table\s+{name_pat}", line)
            if m:
                table = unquote(m.group(1))
                model[table] = {"columns": set(), "measures": set()}
                continue
            if table is None:
                continue
            m = re.match(rf"^\t(column|measure)\s+{name_pat}", line)
            if m:
                kind = "columns" if m.group(1) == "column" else "measures"
                current_measure = unquote(m.group(2)) if kind == "measures" else None
                model[table][kind].add(unquote(m.group(2)))
                if current_measure:
                    MEASURE_HEX[current_measure] = {h.upper() for h in HEXLIT.findall(line)}
                    MEASURE_EXPR[current_measure] = line.split("=", 1)[1] if "=" in line else ""
                continue
            if line.startswith("\t") and not line.startswith("\t\t") and line.strip():
                current_measure = None
            elif current_measure and not re.match(r"^\t\t(formatString|lineageTag|displayFolder|annotation|"
                                                   r"description|dataCategory|isHidden)", line):
                MEASURE_HEX[current_measure] |= {h.upper() for h in HEXLIT.findall(line)}
                MEASURE_EXPR[current_measure] += "\n" + line
    return model


def field_refs(obj, out: list[tuple[str, str, str]]) -> None:
    """Collect (kind, entity, property) for every Measure/Column reference in a visual."""
    if isinstance(obj, dict):
        for kind in ("Measure", "Column"):
            ref = obj.get(kind)
            if isinstance(ref, dict) and "Property" in ref:
                entity = ref.get("Expression", {}).get("SourceRef", {}).get("Entity")
                if entity:
                    out.append((kind, entity, ref["Property"]))
        for value in obj.values():
            field_refs(value, out)
    elif isinstance(obj, list):
        for value in obj:
            field_refs(value, out)


def has_display_units(visual: dict) -> bool:
    for axis in ("valueAxis", "y1AxisReferenceLine", "categoryAxis"):
        for entry in visual.get("objects", {}).get(axis, []):
            if "labelDisplayUnits" in entry.get("properties", {}):
                return True
    return False


def overlap(a: dict, b: dict) -> bool:
    return (a["x"] < b["x"] + b["width"] and b["x"] < a["x"] + a["width"]
            and a["y"] < b["y"] + b["height"] and b["y"] < a["y"] + a["height"])


def _lum(h: str) -> float:
    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(int(h[i:i + 2], 16) / 255) for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def literal(node):
    """Value of {"expr":{"Literal":{"Value":...}}} with quotes/suffix removed, else None."""
    try:
        v = node["expr"]["Literal"]["Value"]
    except (KeyError, TypeError):
        return None
    v = v.strip()
    if v.startswith("'") and v.endswith("'"):
        return v[1:-1]
    return re.sub(r"[DLM]$", "", v)


def colour_options(fill) -> list[str]:
    """Hex colours a Fill can take: a literal, or every hex a bound colour measure returns."""
    try:
        expr = fill["solid"]["color"]["expr"]
    except (KeyError, TypeError):
        return []
    if "Literal" in expr:
        v = literal(fill["solid"]["color"])
        return [v.upper()] if v and HEXLIT.fullmatch(v) else []
    if "Measure" in expr:
        return sorted(MEASURE_HEX.get(expr["Measure"].get("Property", ""), set()))
    return []


def container_prop(v: dict, obj: str, prop: str):
    for entry in v.get("visual", {}).get("visualContainerObjects", {}).get(obj, []):
        if prop in entry.get("properties", {}):
            return entry["properties"][prop]
    return None


def visual_prop(v: dict, obj: str, prop: str):
    for entry in v.get("visual", {}).get("objects", {}).get(obj, []):
        if prop in entry.get("properties", {}):
            return entry["properties"][prop]
    return None


def text_checks(tag: str, v: dict, page_bg: str, allowed_fonts: tuple[str, ...]) -> None:
    vis = v.get("visual", {})
    bg_show = literal(container_prop(v, "background", "show") or {}) != "false"
    bgs = colour_options(container_prop(v, "background", "color")) if bg_show else []
    bgs = bgs or [page_bg]
    bg_fill = container_prop(v, "background", "color") if bg_show else None
    bg_measure = (bg_fill or {}).get("solid", {}).get("color", {}).get("expr", {}).get("Measure", {}).get("Property")
    texts: list[tuple[str, float | None]] = []  # (hex, size in pt)
    paired: list[tuple[str, float | None, str, str]] = []  # (text hex, pt, background hex, status)
    if vis.get("visualType") == "textbox":
        for para in (vis.get("objects", {}).get("general", [{}])[0].get("properties", {}).get("paragraphs", [])):
            for run in para.get("textRuns", []):
                st = run.get("textStyle", {})
                size = st.get("fontSize")
                pt = None
                if isinstance(size, str) and size.endswith("px"):
                    pt = float(size[:-2]) * 0.75
                elif isinstance(size, str) and size.endswith("pt"):
                    pt = float(size[:-2])
                if st.get("color"):
                    texts.append((st["color"].upper(), pt))
                fam = st.get("fontFamily", "")
                if fam and not any(fam.lower().startswith(f.lower()) or f.lower() in fam.lower()
                                   for f in allowed_fonts):
                    warn(f"{tag}: font '{fam.split(',')[0]}' not in the allowed list")
    for obj in ("value", "labels", "categoryLabels"):
        col = visual_prop(v, obj, "fontColor") or visual_prop(v, obj, "color")
        try:
            size = float(literal(visual_prop(v, obj, "fontSize") or {}) or "")  # points
        except ValueError:
            size = None
        fg_measure = (col or {}).get("solid", {}).get("color", {}).get("expr", {}).get("Measure", {}).get("Property")
        fm, bm = switch_map(fg_measure or ""), switch_map(bg_measure or "")
        if fm and bm and fm[0] == bm[0]:  # both driven by the same status: check matching pairs only
            for status in sorted(set(fm[1]) | set(bm[1])) + ["(other)"]:
                fg = fm[1].get(status, fm[2]) if status != "(other)" else fm[2]
                bg = bm[1].get(status, bm[2]) if status != "(other)" else bm[2]
                if fg and bg and HEXLIT.fullmatch(fg) and HEXLIT.fullmatch(bg):
                    paired.append((fg, size, bg, status))
            continue
        for h in colour_options(col) if col else []:
            texts.append((h, size))
    if (not texts and not paired and vis.get("visualType") in ("cardVisual", "card", "multiRowCard")
            and len(bgs) > 1):
        texts.append((THEME_FG, None))  # theme text on a measure-coloured (RAG) card
    for fg, pt in texts:
        if pt is not None and pt < 8:
            err(f"{tag}: text {pt:.0f} pt is below the 8 pt floor")
        elif pt is not None and pt < 9:
            warn(f"{tag}: text {pt:.1f} pt (9 pt or more recommended)")
        for bg in bgs:
            r = contrast(fg, bg)
            target = 3.0 if (pt or 0) >= 18 else 4.5
            if r < target:
                (warn if pt is None else err)(
                    f"{tag}: text {fg} on background {bg} is {r:.2f}:1 (needs {target}:1"
                    + ("; 3:1 is enough only for text of 18 pt or more" if pt is None and r >= 3 else "") + ")"
                    + (" - background comes from a colour measure" if len(bgs) > 1 else ""))
    for fg, pt, bg, status in paired:
        r = contrast(fg, bg)
        target = 3.0 if (pt or 0) >= 18 else 4.5
        if r < target:
            (warn if pt is None else err)(
                f"{tag}: when status is {status}, text {fg} on background {bg} is {r:.2f}:1 (needs {target}:1"
                + ("; 3:1 is enough only for text of 18 pt or more" if (pt or 0) < 18 and r >= 3 else "") + ")")
    for obj, props in vis.get("objects", {}).items():
        for entry in props:
            fs = literal(entry.get("properties", {}).get("fontSize", {}))
            try:
                if fs is not None and float(fs) < 8:
                    err(f"{tag}: {obj} font size {fs} pt is below the 8 pt floor")
            except ValueError:
                pass


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("report", type=Path)
    ap.add_argument("--model", type=Path)
    ap.add_argument("--page", help="only check the page with this displayName")
    ap.add_argument("--style", choices=sorted(STYLE_CAPS), default="house",
                    help="data-visual cap per page: house 8, executive 6, analytical 12, operational 14")
    ap.add_argument("--fonts", help="extra allowed font families, comma-separated (e.g. the client font)")
    args = ap.parse_args()

    report: Path = args.report
    pages_dir = report / "definition" / "pages"
    if not pages_dir.is_dir():
        print(f"ERROR: {pages_dir} not found - is this a PBIR-format .Report folder?")
        return 1

    model_dir = args.model or report.with_name(report.name.replace(".Report", ".SemanticModel"))
    model = read_model(model_dir) if (model_dir / "definition" / "tables").is_dir() else {}
    if not model:
        warn(f"semantic model not found at {model_dir}; field references not checked")

    meta = load_json(pages_dir / "pages.json") or {}
    order = meta.get("pageOrder", [])
    folders = sorted(p.name for p in pages_dir.iterdir() if p.is_dir())
    for missing in sorted(set(order) - set(folders)):
        err(f"pages.json lists page '{missing}' but no folder exists")
    for extra in sorted(set(folders) - set(order)):
        err(f"page folder '{extra}' is not in pages.json pageOrder")

    global THEME_FG
    for tf in sorted((report / "StaticResources").glob("**/*.json")):
        try:
            fg = json.loads(tf.read_text(encoding="utf-8-sig")).get("foreground")
        except Exception:  # noqa: BLE001
            continue
        if isinstance(fg, str) and HEXLIT.fullmatch(fg):
            THEME_FG = fg.upper()
            if "RegisteredResources" in tf.parts:
                break  # a custom theme wins over the base theme
    allowed_fonts = ALLOWED_FONTS + tuple(f.strip() for f in (args.fonts or "").split(",") if f.strip())
    page_names = {}
    for f in folders:
        pj = pages_dir / f / "page.json"
        if pj.exists():
            try:
                page_names[f] = json.loads(pj.read_text(encoding="utf-8-sig")).get("displayName", f)
            except Exception:  # noqa: BLE001
                pass
    checked = 0
    for page_dir in (pages_dir / f for f in folders):
        page = load_json(page_dir / "page.json")
        if page is None:
            continue
        label = page.get("displayName", page_dir.name)
        if args.page and label != args.page:
            continue
        checked += 1
        if page.get("name") != page_dir.name:
            err(f"[{label}] page.json name '{page.get('name')}' != folder '{page_dir.name}'")
        pw, ph = page.get("width", 1600), page.get("height", 900)
        if re.match(r"^(Page \d+|Duplicate of|Copy of)", label):
            warn(f"[{label}] default page name - give it a meaningful name")
        page_bg = "#FFFFFF"
        for entry in page.get("objects", {}).get("background", []):
            opts = colour_options(entry.get("properties", {}).get("color"))
            page_bg = opts[0] if opts else page_bg
        is_drill = "Drillthrough" in json.dumps(page.get("pageBinding", {}))
        has_back = False
        tab_seq: list[tuple[float, float, int, str]] = []

        placed: list[tuple[str, str, dict]] = []
        data_visuals = 0
        for vfile in sorted(page_dir.glob("visuals/*/visual.json")):
            v = load_json(vfile)
            if v is None:
                continue
            vid = vfile.parent.name
            vtype = v.get("visual", {}).get("visualType", "group")
            tag = f"[{label}] {vtype} {vid}"
            if v.get("name") != vid:
                err(f"{tag}: name '{v.get('name')}' != folder name")
            pos = v.get("position", {})
            if v.get("parentGroupName"):
                continue  # grouped children are positioned relative to the group
            x, y, w, h = (pos.get(k, 0) for k in ("x", "y", "width", "height"))
            if x < 0 or y < 0 or x + w > pw + 0.5 or y + h > ph + 0.5:
                err(f"{tag}: outside the {pw}x{ph} page (x={x}, y={y}, w={w}, h={h})")
            full_bleed = vtype == "textbox" and y == 0 and w >= pw - 1
            if not full_bleed:
                if any(round(val) % 5 for val in (x, y, w, h)):
                    warn(f"{tag}: position not on the 5 px grid (x={x}, y={y}, w={w}, h={h})")
                if x < 10 or x + w > pw - 10 + 0.5 or y + h > ph - 10 + 0.5:
                    warn(f"{tag}: inside the 10 px page margin")
            if vtype not in NON_DATA:
                data_visuals += 1
                if literal(container_prop(v, "general", "altText") or {}) in (None, ""):
                    warn(f"{tag}: no alt text")
            title = literal(container_prop(v, "title", "text") or {}) or ""
            if re.match(r"^(Sum|Count|Average|Min|Max) of ", title):
                warn(f"{tag}: title '{title}' reads like a field name - state the measure and unit")
            raw = json.dumps(v)
            if len(set(h.upper() for h in HEXLIT.findall(raw))) > 6:
                warn(f"{tag}: more than 6 hard-coded colours - let the theme drive colour")
            if vtype == "actionButton":
                if "'Back'" in raw:
                    has_back = True
                for target in re.findall(r'"navigationSection"[^}]*?"Value":\s*"\'([^\']+)\'"', raw):
                    if target not in page_names:
                        err(f"{tag}: navigates to page '{target}', which does not exist")
            text_checks(tag, v, page_bg, allowed_fonts)
            tab = pos.get("tabOrder")
            if tab is not None and vtype not in ("shape", "basicShape", "image"):
                tab_seq.append((y, x, tab, vid))
            placed.append((vid, vtype, {"x": x, "y": y, "width": w, "height": h}))

            refs: list[tuple[str, str, str]] = []
            field_refs(v, refs)
            for kind, entity, prop in refs:
                if not model:
                    break
                bucket = "measures" if kind == "Measure" else "columns"
                if entity not in model:
                    err(f"{tag}: table '{entity}' not in semantic model")
                elif prop not in model[entity][bucket]:
                    err(f"{tag}: {kind.lower()} '{entity}[{prop}]' not in semantic model")

            if vtype in CHART_AXIS_TYPES:
                scaled = [p for k, _, p in refs if k == "Measure" and PRESCALED.search(p)]
                if scaled and not has_display_units(v.get("visual", {})):
                    warn(f"{tag}: pre-scaled measure {scaled[0]!r} but no labelDisplayUnits on the axis "
                         "(Desktop may double-scale, e.g. '£130Km')")

        for i, (aid, at, a) in enumerate(placed):
            for bid, bt, b in placed[i + 1:]:
                if overlap(a, b):
                    err(f"[{label}] {at} {aid} overlaps {bt} {bid}")
        cap = STYLE_CAPS[args.style]
        if data_visuals > cap:
            warn(f"[{label}] {data_visuals} data visuals ({args.style} limit {cap}) - consider splitting the page")
        if is_drill and not has_back:
            warn(f"[{label}] drill-through page without a back button")
        # reading order: rows (y within 20 px), then left to right
        ordered = sorted(tab_seq, key=lambda t: (round(t[0] / 20), t[1]))
        tabs = [t[2] for t in ordered]
        if tabs != sorted(tabs):
            first = next(i for i, (a, b) in enumerate(zip(tabs, sorted(tabs))) if a != b)
            warn(f"[{label}] tab order does not follow reading order (first out of place: {ordered[first][3]})")

    for line in errors:
        print(f"ERROR {line}")
    for line in warns:
        print(f"WARN  {line}")
    print(f"\n{checked} page(s) checked: {len(errors)} error(s), {len(warns)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
