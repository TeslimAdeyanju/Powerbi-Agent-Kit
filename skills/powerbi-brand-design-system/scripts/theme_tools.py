"""Build and check Power BI report themes. Standard library only.

  build  Create a theme JSON from approved brand colours.
         python theme_tools.py build --name "Acme Finance" --primary "#1F3A5F" \
             [--secondary "#3E7CB1"] [--accent "#F28E2B" ...] [--font "Segoe UI"] \
             [--good "#009639" --neutral "#FFB81C" --bad "#DA291C"] [--dark] --out theme.json

         [--ibcs]  scenario notation for actual/plan/forecast reporting (AC dark, PY grey; brand stays in chrome)
         [--level AA|AAA]  AAA raises text sizes and contrast targets (low-vision)

  check     Contrast and colour-blind report for a theme (WCAG 2.1 AA by default).
            python theme_tools.py check theme.json [--level AAA] [--out contrast-report.md] [--pair "#FFFFFF:#1F3A5F:text"]
  validate  Validate against Microsoft's official report theme JSON schema (needs `jsonschema`;
            downloads the latest schema from microsoft/powerbi-desktop-samples once and caches it).
            python theme_tools.py validate theme.json [--schema reportThemeSchema-2.160.json]
  preview   HTML preview: palette as seen with normal vision and three colour-vision deficiencies,
            text samples on each background, status colours, contrast badges.
            python theme_tools.py preview theme.json --out theme-preview.html

The build never invents brand colours: series beyond those supplied are filled from a fixed,
colour-blind-safe base set (Okabe-Ito) and are labelled as such in the output.
"""
from __future__ import annotations

import argparse
import colorsys
import json
import sys
from itertools import combinations
from pathlib import Path

OKABE_ITO = ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00", "#F0E442", "#000000"]
LIGHT = {"background": "#FFFFFF", "backgroundLight": "#F3F2F1", "foreground": "#252423",
         "secondaryText": "#605E5C", "border": "#E8EDEE"}
DARK = {"background": "#1B1B1F", "backgroundLight": "#26262B", "foreground": "#F3F2F1",
        "secondaryText": "#C8C6C4", "border": "#3B3A39"}
WHITE, DARK_TEXT = "#FFFFFF", "#252423"


# ---------- colour maths ----------
def hex_to_rgb(h: str) -> tuple[float, float, float]:
    h = h.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        raise ValueError(f"not a hex colour: #{h}")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))  # type: ignore[return-value]


def rgb_to_hex(rgb) -> str:
    return "#" + "".join(f"{round(max(0, min(1, c)) * 255):02X}" for c in rgb)


def _lin(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(h: str) -> float:
    r, g, b = (_lin(c) for c in hex_to_rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def adjust_to(fg: str, bg: str, target: float) -> str | None:
    """Darken or lighten fg (keeping hue) until it reaches target contrast on bg."""
    r, g, b = hex_to_rgb(fg)
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    direction = -1 if luminance(bg) > 0.18 else 1
    for step in range(1, 101):
        nl = l + direction * step / 100
        if not 0 <= nl <= 1:
            break
        cand = rgb_to_hex(colorsys.hls_to_rgb(h, nl, s))
        if contrast(cand, bg) >= target:
            return cand
    return None


# Colour-vision-deficiency simulation (Machado et al. 2009, severity 1.0), applied in linear RGB.
CVD = {
    "protanopia": [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]],
    "deuteranopia": [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]],
    "tritanopia": [[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602], [0.004733, 0.691367, 0.303900]],
}


def _to_lab(lin_rgb) -> tuple[float, float, float]:
    r, g, b = lin_rgb
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
    f = lambda t: t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116  # noqa: E731
    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def delta_e(a: str, b: str, cvd: str | None = None) -> float:
    def lin(h):
        v = [_lin(c) for c in hex_to_rgb(h)]
        if cvd:
            m = CVD[cvd]
            v = [max(0.0, min(1.0, sum(m[i][j] * v[j] for j in range(3)))) for i in range(3)]
        return v
    la, lb = _to_lab(lin(a)), _to_lab(lin(b))
    return sum((p - q) ** 2 for p, q in zip(la, lb)) ** 0.5


# ---------- build ----------
ADJUSTED: dict[str, str] = {}


def min_cvd_distance(c: str, chosen: list[str]) -> float:
    return min((delta_e(c, x, cvd) for x in chosen for cvd in (None, "protanopia", "deuteranopia", "tritanopia")),
               default=999.0)


def pick_series(lead: list[str], bg: str, allow_black: bool, size: int = 8) -> list[str]:
    """Keep the lead colours, then add fill colours one at a time, each time taking the candidate that is
    most distinguishable (min CIE76 deltaE across normal vision and three CVD simulations) from those
    already chosen. Candidates failing 3:1 on the background are first darkened/lightened (hue kept)."""
    ADJUSTED.clear()
    candidates = []
    for c in OKABE_ITO:
        if c == "#000000" and not allow_black:
            continue
        fixed = c if contrast(c, bg) >= 3.0 else adjust_to(c, bg, 3.0)
        if fixed:
            if fixed != c:
                ADJUSTED[c] = fixed
            candidates.append(fixed)
    series = list(lead)
    while len(series) < size and candidates:
        best = max(candidates, key=lambda c: min_cvd_distance(c, series))
        if min_cvd_distance(best, series) < 10:  # nothing left that stays distinct; stop short
            break
        series.append(best)
        candidates.remove(best)
    return series

IBCS = {"AC": "#404040", "PY": "#8C8C8C"}  # actual = solid dark; prior year = grey (3.4:1 on white)


def solid(c: str) -> dict:
    return {"solid": {"color": c}}


def build(args) -> int:
    base = DARK if args.dark else LIGHT
    primary = args.primary.upper()
    brand = [c.upper() for c in [args.primary, args.secondary, *(args.accent or [])] if c]
    if args.ibcs:
        # Notation beats branding: data colours carry scenario meaning; the brand stays in the chrome.
        lead = [IBCS["AC"], IBCS["PY"]] if not args.dark else ["#F3F2F1", "#A19F9D"]
        series = pick_series(lead, base["background"], allow_black=False)
        brand_series: list[str] = []
    else:
        series = pick_series(brand, base["background"], allow_black=not args.dark)
        brand_series = brand
    adjusted = {c: a for c, a in ADJUSTED.items() if a in series}
    title_text = WHITE if contrast(WHITE, primary) >= contrast(DARK_TEXT, primary) else DARK_TEXT
    font, semibold = args.font, (f"{args.font} Semibold" if args.font.startswith("Segoe UI") else args.font)
    bump = 1 if args.level == "AAA" else 0
    fg, fg2, card, page_bg, border = (base["foreground"], base["secondaryText"], base["background"],
                                      base["backgroundLight"], base["border"])
    if args.level == "AAA" and contrast(fg2, card) < 7.0:
        fg2 = adjust_to(fg2, card, 7.0) or fg

    def tc(size, colour=fg, family=font):
        return {"fontSize": size + bump, "fontFace": family, "color": colour}

    theme = {
        "name": args.name,
        "dataColors": series,
        "background": card, "backgroundLight": page_bg, "foreground": fg,
        "foregroundNeutralSecondary": fg2, "secondaryBackground": border,
        "tableAccent": primary,
        "good": args.good.upper(), "neutral": args.neutral.upper(), "bad": args.bad.upper(),
        "maximum": primary, "center": args.neutral.upper(), "minimum": args.bad.upper(),
        "null": border, "hyperlink": primary,
        "textClasses": {
            "callout": tc(28, fg, semibold), "title": tc(12, fg, semibold), "header": tc(12, fg, semibold),
            "largeTitle": tc(20, fg, semibold), "dataTitle": tc(14, fg, semibold),
            "label": tc(10, fg2), "semiboldLabel": tc(10, fg, semibold), "boldLabel": tc(10, fg, semibold),
            "largeLabel": tc(12, fg), "smallLabel": tc(9, fg2), "lightLabel": tc(10, fg2),
            "largeLightLabel": tc(12, fg2), "smallLightLabel": tc(9, fg2), "smallDataLabel": tc(9, fg),
        },
        "visualStyles": {
            "*": {"*": {
                "background": [{"show": True, "color": solid(card), "transparency": 0}],
                "border": [{"show": True, "color": solid(border), "radius": 6}],
                "dropShadow": [{"show": False}],
                "title": [{"show": True, "fontFamily": semibold, "fontSize": 12 + bump, "fontColor": solid(fg)}],
                "categoryAxis": [{"showAxisTitle": False, "gridlineShow": False}],
                "valueAxis": [{"showAxisTitle": False, "gridlineShow": False}],
                "legend": [{"showTitle": False}],
            }},
            "page": {"*": {
                "background": [{"color": solid(page_bg), "transparency": 0}],
                "outspace": [{"color": solid(page_bg), "transparency": 0}],
                "outspacePane": [{"backgroundColor": solid(card), "foregroundColor": solid(fg),
                                  "borderColor": solid(border), "fontFamily": font, "transparency": 0}],
                "filterCard": [{"$id": "Available", "backgroundColor": solid(card), "foregroundColor": solid(fg),
                                "borderColor": solid(border), "fontFamily": font, "transparency": 0}],
            }},
            "cardVisual": {"*": {
                "dropShadow": [{"show": True, "color": solid("#000000"), "shadowBlur": 8, "transparency": 88}],
            }},
            "pivotTable": {"*": {
                "columnHeaders": [{"fontFamily": semibold, "fontColor": solid(fg), "backColor": solid(page_bg)}],
                "total": [{"fontFamily": semibold}],
            }},
            "tableEx": {"*": {
                "columnHeaders": [{"fontFamily": semibold, "fontColor": solid(fg), "backColor": solid(page_bg)}],
                "total": [{"fontFamily": semibold}],
            }},
        },
    }
    Path(args.out).write_text(json.dumps(theme, indent=2) + chr(10), encoding="utf-8")
    print(f"wrote {args.out}")
    if args.ibcs:
        print("IBCS: dataColors[0] = AC (actual), [1] = PY (prior year). PL (outlined) and FC (hatched) are per-visual"
              " formatting, not theme colours. Brand colour is used only for chrome (title bar, accents).")
    else:
        print(f"brand series: {brand_series}")
        filled = [c for c in series if c not in brand_series]
        if filled:
            print(f"filled from Okabe-Ito (not brand - confirm with the user): {filled}")
    for a, b in adjusted.items():
        print(f"adjusted for 3:1 contrast: {a} -> {b}")
    for c in brand_series:
        if contrast(c, base["background"]) < 3.0:
            print(f"WARNING brand colour {c} is only {contrast(c, base['background']):.2f}:1 on the background - "
                  "use it for fills with labels/outlines, or agree a darker variant with the client")
    print(f"title-bar text on primary: {title_text} ({contrast(title_text, primary):.2f}:1)")
    print("next: theme_tools.py validate, then check, then preview")
    return 0


# ---------- check ----------
def check(args) -> int:
    theme = json.loads(Path(args.theme).read_text(encoding="utf-8-sig"))
    if "name" not in theme:
        print("ERROR: theme has no 'name' (required by Power BI)")
        return 1
    bg = theme.get("background", "#FFFFFF")
    page = theme.get("backgroundLight", bg)
    fg = theme.get("foreground", DARK_TEXT)
    series = theme.get("dataColors", [])
    rows: list[tuple[str, str, str, str, float, float]] = []  # check, fg, bg, kind, ratio, target

    targets = ({"text": 7.0, "large": 4.5, "mark": 3.0} if getattr(args, "level", "AA") == "AAA"
               else {"text": 4.5, "large": 3.0, "mark": 3.0})

    def add(label, a, b, kind):
        target = targets[kind]
        rows.append((label, a.upper(), b.upper(), kind, contrast(a, b), target))

    add("Body text on visual background", fg, bg, "text")
    add("Body text on page background", fg, page, "text")
    for cls, spec in (theme.get("textClasses") or {}).items():
        if "color" in spec:
            kind = "large" if spec.get("fontSize", 0) >= 18 else "text"
            if cls not in ("callout", "title", "header", "label", "largeTitle", "dataTitle"):
                continue  # report the classes visuals actually use most; the rest share these colours
            add(f"textClasses.{cls} ({spec.get('fontSize', '?')} pt)", spec["color"], bg, kind)
    primary = theme.get("tableAccent") or (series[0] if series else fg)
    best = WHITE if contrast(WHITE, primary) >= contrast(DARK_TEXT, primary) else DARK_TEXT
    add("Title-bar text on primary", best, primary, "text")
    for i, c in enumerate(series, 1):
        add(f"Data colour {i} as chart mark", c, bg, "mark")
    for key in ("good", "neutral", "bad"):
        if key in theme:
            c = theme[key]
            add(f"Status '{key}' as mark/indicator", c, bg, "mark")
            on = WHITE if contrast(WHITE, c) >= contrast(DARK_TEXT, c) else DARK_TEXT
            add(f"Best text on status '{key}' background", on, c, "text")
    for spec in args.pair or []:
        a, b, kind = (spec.split(":") + ["text"])[:3]
        add(f"Custom pair {a} on {b}", a, b, kind)

    out = [f"# Contrast report - {theme['name']}", "",
           f"Standard: WCAG 2.1 {getattr(args, 'level', 'AA')} (text {targets['text']}:1, large text {targets['large']}:1, "
           f"graphical marks {targets['mark']}:1).", "",
           "| Check | Foreground | Background | Ratio | Target | Result | Suggested fix |",
           "|---|---|---|---|---|---|---|"]
    fails = 0
    for label, a, b, kind, ratio, target in rows:
        ok = ratio >= target
        fix = "" if ok else (adjust_to(a, b, target) or "no hue-preserving fix; change colour")
        fails += 0 if ok else 1
        out.append(f"| {label} | `{a}` | `{b}` | {ratio:.2f}:1 | {target}:1 | {'Pass' if ok else '**Fail**'} | "
                   f"{f'`{fix}`' if fix.startswith('#') else fix} |")

    out += ["", "## Colour-blind separation of data colours", "",
            "Pairs of data colours whose difference (CIE76 ΔE) falls below 12 under a simulated",
            "colour-vision deficiency are hard to tell apart; don't place them next to each other, or add",
            "labels/patterns.", ""]
    close = []
    for (i, a), (j, b) in combinations(enumerate(series, 1), 2):
        for cvd in ("normal", "protanopia", "deuteranopia", "tritanopia"):
            d = delta_e(a, b, None if cvd == "normal" else cvd)
            if d < 12:
                close.append(f"- Series {i} `{a}` vs {j} `{b}`: ΔE {d:.1f} under {cvd}")
    out += close or ["- No problem pairs found."]
    out += ["", "## Notes", "",
            "- Marks that fail 3:1 can still be used as fills if each has a data label or a darker outline.",
            "- Status must never rely on colour alone: pair with a word, arrow or icon.",
            f"- {fails} failing combination(s)."]
    text = "\n".join(out) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"wrote {args.out}: {fails} failing combination(s), {len(close)} colour-blind warning(s)")
    else:
        sys.stdout.write(text)
    return 0


# ---------- validate ----------
SCHEMA_URL = ("https://raw.githubusercontent.com/microsoft/powerbi-desktop-samples/main/"
              "Report%20Theme%20JSON%20Schema/{name}")
SCHEMA_LIST = ("https://api.github.com/repos/microsoft/powerbi-desktop-samples/contents/"
               "Report%20Theme%20JSON%20Schema")


def _latest_schema(cache: Path) -> Path:
    import urllib.request
    cache.mkdir(parents=True, exist_ok=True)
    try:
        with urllib.request.urlopen(urllib.request.Request(SCHEMA_LIST, headers={"User-Agent": "theme-tools"}),
                                    timeout=30) as r:
            names = [e["name"] for e in json.load(r) if e["name"].startswith("reportThemeSchema-")]
        name = max(names, key=lambda n: [int(x) for x in n.split("-")[1].removesuffix(".json").split(".")])
    except Exception:  # offline or rate-limited: fall back to the newest cached copy
        cached = sorted(cache.glob("reportThemeSchema-*.json"))
        if not cached:
            raise
        return cached[-1]
    target = cache / name
    if not target.exists():
        with urllib.request.urlopen(SCHEMA_URL.format(name=name), timeout=60) as r:
            target.write_bytes(r.read())
    return target


def validate(args) -> int:
    try:
        import jsonschema
    except ImportError:
        print("jsonschema is not installed: pip install jsonschema")
        return 2
    theme = json.loads(Path(args.theme).read_text(encoding="utf-8-sig"))
    schema_path = Path(args.schema) if args.schema else _latest_schema(Path(__file__).with_name(".schema-cache"))
    schema = json.loads(schema_path.read_text(encoding="utf-8-sig"))
    validator = jsonschema.Draft7Validator(schema)
    errors = sorted(validator.iter_errors(theme), key=lambda e: list(e.absolute_path))
    for e in errors[:40]:
        where = "/".join(str(p) for p in e.absolute_path) or "(root)"
        print(f"ERROR {where}: {e.message[:200]}")
    print(f"{args.theme}: {len(errors)} schema error(s) against {schema_path.name}")
    return 1 if errors else 0


# ---------- preview ----------
def simulate(h: str, cvd: str) -> str:
    v = [_lin(c) for c in hex_to_rgb(h)]
    m = CVD[cvd]
    lin = [max(0.0, min(1.0, sum(m[i][j] * v[j] for j in range(3)))) for i in range(3)]
    enc = [12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055 for c in lin]
    return rgb_to_hex(enc)


def preview(args) -> int:
    from html import escape
    t = json.loads(Path(args.theme).read_text(encoding="utf-8-sig"))
    bg, page, fg = t.get("background", "#FFFFFF"), t.get("backgroundLight", "#F3F2F1"), t.get("foreground", DARK_TEXT)
    primary = t.get("tableAccent") or t["dataColors"][0]
    font = (t.get("textClasses", {}).get("label", {}) or {}).get("fontFace", "Segoe UI")

    def badge(a, b, target):
        r = contrast(a, b)
        return (f'<span class="b {"ok" if r >= target else "bad"}">{r:.1f}:1 '
                f'{"pass" if r >= target else "fail"}</span>')

    rows = []
    for label, cvd in (("Normal vision", None), ("Protanopia", "protanopia"),
                       ("Deuteranopia", "deuteranopia"), ("Tritanopia", "tritanopia")):
        sw = "".join(f'<div class="sw" style="background:{simulate(c, cvd) if cvd else c}" title="{c}">'
                     f'<span>{i}</span></div>' for i, c in enumerate(t["dataColors"], 1))
        rows.append(f"<tr><th>{label}</th><td>{sw}</td></tr>")
    marks = "".join(f'<tr><td><span class="dot" style="background:{c}"></span>{c}</td><td>{badge(c, bg, 3.0)}</td></tr>'
                    for c in t["dataColors"])
    status = ""
    for key in ("good", "neutral", "bad"):
        if key in t:
            c = t[key]
            on = WHITE if contrast(WHITE, c) >= contrast(DARK_TEXT, c) else DARK_TEXT
            status += (f'<div class="kpi" style="background:{c};color:{on}"><small>{key.title()}</small>'
                       f'<b>£12.3m ▲</b>{badge(on, c, 4.5)}</div>')
    html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{escape(t['name'])} - theme preview</title>
<style>body{{font-family:'{font}',Segoe UI,Arial,sans-serif;background:{page};color:{fg};margin:0;padding:24px}}
h1{{margin:0 0 4px;font-size:22px}} h2{{font-size:15px;margin:24px 0 8px}}
.bar{{background:{primary};color:{WHITE if contrast(WHITE, primary) >= contrast(DARK_TEXT, primary) else DARK_TEXT};padding:14px 20px;font-size:20px;font-weight:600;border-radius:4px}}
.card{{background:{bg};border:1px solid {t.get('null', '#E8EDEE')};border-radius:6px;padding:16px;margin-top:16px}}
table{{border-collapse:collapse}} th{{text-align:left;padding:6px 12px 6px 0;font-weight:600;font-size:13px}}
td{{padding:4px 8px 4px 0;font-size:13px}} .sw{{display:inline-block;width:56px;height:40px;margin-right:4px;border-radius:3px;position:relative}}
.sw span{{position:absolute;left:4px;top:2px;font-size:10px;color:#fff;text-shadow:0 0 2px #000}}
.dot{{display:inline-block;width:14px;height:14px;border-radius:3px;margin-right:8px;vertical-align:middle}}
.b{{font-size:11px;padding:1px 6px;border-radius:8px;margin-left:8px}} .ok{{background:#DFF6DD;color:#107C10}} .bad{{background:#FDE7E9;color:#A4262C}}
.kpi{{display:inline-block;width:200px;padding:12px;margin-right:10px;border-radius:6px}} .kpi small{{display:block;font-size:12px}} .kpi b{{font-size:26px;display:block}}
</style></head><body>
<div class="bar">{escape(t['name'])} — title bar {badge(WHITE if contrast(WHITE, primary) >= contrast(DARK_TEXT, primary) else DARK_TEXT, primary, 4.5)}</div>
<div class="card"><h2>Data colours as seen with colour-vision deficiencies</h2><table>{''.join(rows)}</table>
<p style="font-size:12px">Adjacent swatches that merge in any row should not be neighbours in a chart, or need labels.</p></div>
<div class="card"><h2>Text</h2><p style="color:{fg}">Body text on visual background {badge(fg, bg, 4.5)}</p>
<p style="color:{fg};background:{page};padding:6px">Body text on page background {badge(fg, page, 4.5)}</p>
<p style="color:{t.get('foregroundNeutralSecondary', '#605E5C')}">Secondary text {badge(t.get('foregroundNeutralSecondary', '#605E5C'), bg, 4.5)}</p></div>
<div class="card"><h2>Data colours as chart marks (target 3:1 on the visual background)</h2><table>{marks}</table></div>
<div class="card"><h2>Status colours (KPI backgrounds, best text colour)</h2>{status}</div>
</body></html>"""
    Path(args.out).write_text(html, encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--name", required=True)
    b.add_argument("--primary", required=True)
    b.add_argument("--secondary")
    b.add_argument("--accent", action="append")
    b.add_argument("--font", default="Segoe UI")
    b.add_argument("--good", default="#009639")
    b.add_argument("--neutral", default="#FFB81C")
    b.add_argument("--bad", default="#DA291C")
    b.add_argument("--dark", action="store_true")
    b.add_argument("--ibcs", action="store_true")
    b.add_argument("--level", choices=["AA", "AAA"], default="AA")
    b.add_argument("--out", required=True)
    c = sub.add_parser("check")
    c.add_argument("theme")
    c.add_argument("--out")
    c.add_argument("--pair", action="append", help="FG:BG[:text|large|mark]")
    c.add_argument("--level", choices=["AA", "AAA"], default="AA")
    v = sub.add_parser("validate")
    v.add_argument("theme")
    v.add_argument("--schema", help="path to a reportThemeSchema-*.json (default: latest, downloaded and cached)")
    pv = sub.add_parser("preview")
    pv.add_argument("theme")
    pv.add_argument("--out", required=True)
    args = ap.parse_args()
    return {"build": build, "check": check, "validate": validate, "preview": preview}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
