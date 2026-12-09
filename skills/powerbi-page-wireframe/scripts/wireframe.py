"""Render a Power BI page layout (JSON) to an SVG wireframe and a Markdown layout table, and check it.

Usage:
    python wireframe.py <page-layout.json> [--svg out.svg] [--md out.md] [--theme theme.json]
    python wireframe.py --report <Name.Report> --page "<displayName>" [--svg ...] [--md ...] [--emit-layout out.json]

The second form draws a page that is already built (PBIR) - with its tab order as numbered badges and
every visual that fails a check outlined in red - and can write it back out as a layout JSON, the
starting point for a redesign.

Layout JSON (the single source the builder implements):
{
  "page": {"name": "Cash Flow", "width": 1600, "height": 900, "purpose": "...", "audience": "..."},
  "visuals": [
    {"id": "T1", "zone": "Title bar", "type": "textbox", "x": 0, "y": 0, "w": 1600, "h": 70,
     "title": "Report title - Cash Flow"},
    {"id": "K1", "zone": "KPI row", "type": "cardVisual", "x": 10, "y": 85, "w": 380, "h": 130,
     "title": "Closing cash (£m)", "fields": ["[Closing Cash (£m)]"], "filters": [], "purpose": "Headline",
     "interactions": "Filtered by Year slicer", "status": "existing | new measure needed"}
  ]
}

Checks: inside the page, 10 px margin (title bar exempt), 5 px grid, no overlaps, <= 8 data visuals,
and (when visuals carry a "tab" number) tab order follows reading order.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html import escape
from pathlib import Path

NON_DATA = {"textbox", "shape", "basicShape", "image", "actionButton", "slicer"}
SHORT = {"cardVisual": "KPI card", "clusteredBarChart": "Bar chart", "clusteredColumnChart": "Column chart",
         "columnChart": "Column chart", "lineChart": "Line chart", "pivotTable": "Matrix", "tableEx": "Table",
         "waterfallChart": "Waterfall", "donutChart": "Donut", "slicer": "Slicer", "textbox": "Text",
         "areaChart": "Area chart", "lineClusteredColumnComboChart": "Combo chart", "actionButton": "Button"}


def check(page: dict, visuals: list[dict]) -> list[str]:
    pw, ph = page.get("width", 1600), page.get("height", 900)
    issues = []
    for v in visuals:
        x, y, w, h = v["x"], v["y"], v["w"], v["h"]
        tag = f"{v['id']} ({v['type']})"
        if x < 0 or y < 0 or x + w > pw or y + h > ph:
            issues.append(f"ERROR {tag}: outside the {pw}x{ph} page")
        full_bleed = v["type"] == "textbox" and y == 0 and w >= pw - 1
        if not full_bleed:
            if any(val % 5 for val in (x, y, w, h)):
                issues.append(f"WARN  {tag}: not on the 5 px grid")
            if x < 10 or x + w > pw - 10 or y + h > ph - 10:
                issues.append(f"WARN  {tag}: inside the 10 px margin")
    for i, a in enumerate(visuals):
        for b in visuals[i + 1:]:
            if a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"] and a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"]:
                issues.append(f"ERROR {a['id']} overlaps {b['id']}")
    n = sum(v["type"] not in NON_DATA for v in visuals)
    if n > 8:
        issues.append(f"WARN  {n} data visuals (house limit 8)")
    tabbed = sorted((v for v in visuals if v.get("tab") is not None and v["type"] not in ("shape", "basicShape", "image")),
                    key=lambda v: (round(v["y"] / 20), v["x"]))
    for prev, cur in zip(tabbed, tabbed[1:]):
        if cur["tab"] < prev["tab"]:
            issues.append(f"WARN  {cur['id']} tab order: reached before {prev['id']} although it sits after it")
    return issues


def _lit(node):
    try:
        return str(node["expr"]["Literal"]["Value"]).strip("'")
    except (KeyError, TypeError):
        return None


def _refs(obj, out: list[str]) -> None:
    if isinstance(obj, dict):
        for kind in ("Measure", "Column"):
            ref = obj.get(kind)
            if isinstance(ref, dict) and "Property" in ref:
                ent = ref.get("Expression", {}).get("SourceRef", {}).get("Entity", "")
                label = f"[{ref['Property']}]" if kind == "Measure" else f"{ent}[{ref['Property']}]"
                if label not in out:
                    out.append(label)
        for val in obj.values():
            _refs(val, out)
    elif isinstance(obj, list):
        for val in obj:
            _refs(val, out)


def from_report(report: Path, page_name: str) -> tuple[dict, list[dict]]:
    """Read a built PBIR page into the layout shape (page + visuals with tab order)."""
    pages_dir = report / "definition" / "pages"
    names = []
    for pj in sorted(pages_dir.glob("*/page.json")):
        page = json.loads(pj.read_text(encoding="utf-8-sig"))
        names.append(page.get("displayName", pj.parent.name))
        if page.get("displayName") != page_name and pj.parent.name != page_name:
            continue
        visuals = []
        for i, vf in enumerate(sorted(pj.parent.glob("visuals/*/visual.json")), 1):
            v = json.loads(vf.read_text(encoding="utf-8-sig"))
            if v.get("parentGroupName"):
                continue
            pos, vis = v.get("position", {}), v.get("visual", {})
            vtype = vis.get("visualType", "group")
            title = ""
            for e in vis.get("visualContainerObjects", {}).get("title", []):
                title = _lit(e.get("properties", {}).get("text")) or title
            if not title and vtype == "textbox":
                for e in vis.get("objects", {}).get("general", []):
                    runs = [r.get("value", "") for p in e.get("properties", {}).get("paragraphs", [])
                            for r in p.get("textRuns", [])]
                    title = " ".join(runs).strip()[:110]
            fields: list[str] = []
            _refs(vis.get("query", {}), fields)
            visuals.append({
                "id": f"V{i}", "folder": vf.parent.name, "type": vtype,
                "x": round(pos.get("x", 0)), "y": round(pos.get("y", 0)),
                "w": round(pos.get("width", 0)), "h": round(pos.get("height", 0)),
                "tab": pos.get("tabOrder"), "title": title, "fields": fields, "status": "existing"})
        return ({"name": page.get("displayName", ""), "width": page.get("width", 1600),
                 "height": page.get("height", 900)}, visuals)
    raise SystemExit(f"page '{page_name}' not found; pages: {', '.join(names)}")


def svg(page: dict, visuals: list[dict], theme: dict, flagged: set[str] | None = None) -> str:
    flagged = flagged or set()
    # badges show the position in the tab sequence (1, 2, 3 ...), not Power BI's raw tabOrder values
    seq = sorted((v for v in visuals if v.get("tab") is not None), key=lambda v: v["tab"])
    rank = {v["id"]: i for i, v in enumerate(seq, 1)}
    pw, ph = page.get("width", 1600), page.get("height", 900)
    primary = theme.get("tableAccent") or (theme.get("dataColors") or ["#003087"])[0]
    page_bg = theme.get("backgroundLight", "#F3F2F1")
    fg = theme.get("foreground", "#252423")
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {pw} {ph}" width="{pw}" height="{ph}" '
           f'font-family="Segoe UI, Arial, sans-serif">',
           f'<rect width="{pw}" height="{ph}" fill="{page_bg}"/>']
    for v in visuals:
        x, y, w, h = v["x"], v["y"], v["w"], v["h"]
        is_title = v["type"] == "textbox" and y == 0 and w >= pw - 1
        fill, text = (primary, "#FFFFFF") if is_title else ("#FFFFFF", fg)
        dash = ' stroke-dasharray="6 4"' if "new" in str(v.get("status", "")).lower() else ""
        stroke = ('stroke="#D5281B" stroke-width="4"' if v["id"] in flagged
                  else 'stroke="#C8C6C4" stroke-width="1.5"')
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{0 if is_title else 6}" fill="{fill}" '
                   f'{stroke}{dash}/>')
        if v.get("tab") is not None:
            bx, by = x + w - 16, y + 16
            out.append(f'<circle cx="{bx}" cy="{by}" r="12" fill="#330072"/>'
                       f'<text x="{bx}" y="{by + 4}" fill="#FFFFFF" font-size="11" font-weight="700" '
                       f'text-anchor="middle">{rank[v["id"]]}</text>')
        title = escape(v.get("title", ""))
        if is_title:
            out.append(f'<text x="{x + 24}" y="{y + h / 2 + 7}" fill="{text}" font-size="20" font-weight="600">{title}</text>')
            continue
        kind = escape(SHORT.get(v["type"], v["type"]))
        out.append(f'<text x="{x + 12}" y="{y + 24}" fill="{text}" font-size="15" font-weight="600">{title}</text>')
        out.append(f'<text x="{x + 12}" y="{y + 44}" fill="#605E5C" font-size="12">{escape(v["id"])} · {kind}</text>')
        for k, f in enumerate((v.get("fields") or [])[:4]):
            if y + 64 + k * 17 < y + h - 6:
                out.append(f'<text x="{x + 12}" y="{y + 64 + k * 17}" fill="#605E5C" font-size="12">{escape(str(f))}</text>')
        # a faint glyph so the visual type reads at a glance
        cx, cy = x + w - 40, y + h - 30
        t = v["type"]
        if "Bar" in t:
            out += [f'<rect x="{cx - 20}" y="{cy - 14 + i * 9}" width="{36 - i * 10}" height="6" fill="{primary}" opacity="0.35"/>' for i in range(3)]
        elif "Column" in t or "column" in t or "waterfall" in t:
            out += [f'<rect x="{cx - 20 + i * 12}" y="{cy - 6 * i}" width="8" height="{12 + 6 * i}" fill="{primary}" opacity="0.35"/>' for i in range(3)]
        elif "line" in t or "area" in t:
            out.append(f'<polyline points="{cx - 22},{cy + 8} {cx - 8},{cy - 2} {cx + 4},{cy + 4} {cx + 20},{cy - 12}" fill="none" stroke="{primary}" stroke-width="3" opacity="0.5"/>')
        elif t == "cardVisual":
            ref = " ".join(v.get("fields") or []) + " " + v.get("title", "")
            sample = ("0.0%" if "%" in ref else "£0.0bn" if "bn" in ref else "£0.0m" if "£" in ref
                      else "0.00" if "ratio" in ref.lower() else "0")
            out.append(f'<text x="{x + 12}" y="{y + h - 16}" fill="{primary}" font-size="30" font-weight="600" opacity="0.5">{sample}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def markdown(page: dict, visuals: list[dict], issues: list[str]) -> str:
    lines = [f"# Page layout - {page.get('name', '')}", ""]
    for k in ("purpose", "audience"):
        if page.get(k):
            lines.append(f"- **{k.title()}:** {page[k]}")
    lines += ["", "| ID | Zone | Visual type | Position (x, y) | Size (w × h) | Fields / measures | Filters | "
              "Interactions | Purpose | Status |", "|---|---|---|---|---|---|---|---|---|---|"]
    for v in visuals:
        lines.append(
            f"| {v['id']} | {v.get('zone', '')} | {v['type']} | {v['x']}, {v['y']} | {v['w']} × {v['h']} | "
            f"{'; '.join(v.get('fields') or [])} | {'; '.join(v.get('filters') or [])} | "
            f"{v.get('interactions', '')} | {v.get('purpose', v.get('title', ''))} | {v.get('status', '')} |")
    lines += ["", "## Layout checks", ""] + ([f"- {i}" for i in issues] or ["- All checks passed."])
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("layout", type=Path, nargs="?")
    ap.add_argument("--report", type=Path, help="draw a built page from this .Report folder instead")
    ap.add_argument("--page", help="page displayName (with --report)")
    ap.add_argument("--emit-layout", type=Path, help="write the built page as a layout JSON (with --report)")
    ap.add_argument("--svg", type=Path)
    ap.add_argument("--md", type=Path)
    ap.add_argument("--theme", type=Path)
    a = ap.parse_args()
    if a.report:
        if not a.page:
            ap.error("--report needs --page")
        page, visuals = from_report(a.report, a.page)
        if a.emit_layout:
            a.emit_layout.write_text(json.dumps({"page": page, "visuals": visuals}, indent=2, ensure_ascii=False) + "\n",
                                     encoding="utf-8")
            print(f"wrote {a.emit_layout}")
        if not a.theme:
            themes = sorted((a.report / "StaticResources" / "RegisteredResources").glob("*.json"))
            a.theme = themes[0] if themes else None
    elif a.layout:
        spec = json.loads(a.layout.read_text(encoding="utf-8-sig"))
        page, visuals = spec["page"], spec["visuals"]
    else:
        ap.error("give a layout JSON or --report")
    theme = json.loads(a.theme.read_text(encoding="utf-8-sig")) if a.theme else {}
    issues = check(page, visuals)
    flagged = {m for i in issues for m in re.findall(r"\b(V?[A-Z]+\d+)\b", i)} & {v["id"] for v in visuals}
    if a.svg:
        a.svg.write_text(svg(page, visuals, theme, flagged), encoding="utf-8")
        print(f"wrote {a.svg}")
    if a.md:
        a.md.write_text(markdown(page, visuals, issues), encoding="utf-8")
        print(f"wrote {a.md}")
    for i in issues:
        print(i)
    print(f"{len(visuals)} visual(s), {sum(i.startswith('ERROR') for i in issues)} error(s)")
    return 1 if any(i.startswith("ERROR") for i in issues) else 0


if __name__ == "__main__":
    sys.exit(main())
