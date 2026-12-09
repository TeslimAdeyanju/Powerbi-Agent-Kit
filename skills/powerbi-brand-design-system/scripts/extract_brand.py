"""Propose brand colours and fonts from a brand source. Standard library only.

Usage:
    python extract_brand.py <source> [--top 12]

Sources:
  .pptx / .potx / .thmx   Office theme: dk1/lt1/dk2/lt2, accent1-6, hyperlink, major/minor fonts
                          (the most reliable source - it is the company's own declared palette).
  .css / .html / .svg     Colour frequency (hex, rgb()), CSS custom properties such as --brand-primary,
                          and font-family declarations.
  http(s)://...           Fetches the page and its linked stylesheets, then as above.
  .png / .jpg logos       Not read here: view the image and propose colours by eye, then confirm.

Output is a PROPOSAL: present it to the user and get the primary/secondary colours confirmed before
building a theme. Near-white, near-black and greys are listed separately as neutrals.
"""
from __future__ import annotations

import argparse
import colorsys
import re
import sys
import urllib.parse
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
HEX = re.compile(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
RGB = re.compile(r"rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})")
VAR = re.compile(r"(--[\w-]*(?:brand|primary|secondary|accent|main|theme|color|colour)[\w-]*)\s*:\s*([^;}{]+)", re.I)
FONT = re.compile(r"font-family\s*:\s*([^;}{]+)", re.I)


def norm(h: str) -> str:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return "#" + h.upper()


def is_neutral(h: str) -> bool:
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    _, l, s = colorsys.rgb_to_hls(r, g, b)
    return s < 0.12 or l > 0.94 or l < 0.06


def from_office(path: Path) -> int:
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if re.search(r"theme/theme\d*\.xml$", n)] or \
                [n for n in z.namelist() if n.endswith("theme1.xml")]
        if not names:
            print("no Office theme found in the file")
            return 1
        root = ET.fromstring(z.read(sorted(names)[0]))
    scheme = root.find(f".//{A}clrScheme")
    print(f"Office theme: {root.get('name')}  colour scheme: {scheme.get('name') if scheme is not None else '?'}")
    print("\n| Slot | Colour | Typical role |\n|---|---|---|")
    roles = {"dk1": "text (dark 1)", "lt1": "background (light 1)", "dk2": "dark 2 - often the brand primary",
             "lt2": "light 2", "accent1": "accent 1 - usually the lead brand colour", "accent2": "accent 2",
             "accent3": "accent 3", "accent4": "accent 4", "accent5": "accent 5", "accent6": "accent 6",
             "hlink": "hyperlink", "folHlink": "followed hyperlink"}
    for el in list(scheme) if scheme is not None else []:
        slot = el.tag.replace(A, "")
        node = el[0] if len(el) else None
        if node is None:
            continue
        val = node.get("lastClr") if node.tag.endswith("sysClr") else node.get("val")
        if val and len(val) == 6:
            print(f"| {slot} | `#{val.upper()}` | {roles.get(slot, '')} |")
    fonts = root.find(f".//{A}fontScheme")
    if fonts is not None:
        major = fonts.find(f"{A}majorFont/{A}latin")
        minor = fonts.find(f"{A}minorFont/{A}latin")
        print(f"\nFonts: headings {major.get('typeface') if major is not None else '?'}, "
              f"body {minor.get('typeface') if minor is not None else '?'}")
    return 0


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (brand-extract)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode(r.headers.get_content_charset() or "utf-8", "replace")


def from_text(texts: list[str], top: int) -> int:
    counts: Counter[str] = Counter()
    variables, fonts = {}, Counter()
    for t in texts:
        counts.update(norm(m) for m in HEX.findall(t))
        counts.update("#%02X%02X%02X" % tuple(min(255, int(v)) for v in m) for m in RGB.findall(t))
        for name, value in VAR.findall(t):
            variables.setdefault(name.strip(), value.strip())
        fonts.update(f.split(",")[0].strip().strip("'\"") for f in FONT.findall(t))
    if variables:
        print("| CSS variable | Value |\n|---|---|")
        for k, v in list(variables.items())[:20]:
            print(f"| `{k}` | `{v[:40]}` |")
        print()
    chroma = [(c, n) for c, n in counts.most_common() if not is_neutral(c)]
    neutral = [(c, n) for c, n in counts.most_common() if is_neutral(c)]
    print("| Candidate brand colour | Uses |\n|---|---|")
    for c, n in chroma[:top]:
        print(f"| `{c}` | {n} |")
    print("\nNeutrals: " + ", ".join(f"`{c}` ({n})" for c, n in neutral[:8]))
    if fonts:
        print("Fonts: " + ", ".join(f"{f} ({n})" for f, n in fonts.most_common(5)))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source")
    ap.add_argument("--top", type=int, default=12)
    a = ap.parse_args()
    src = a.source
    if src.lower().startswith(("http://", "https://")):
        html = fetch(src)
        texts = [html]
        for href in re.findall(r'<link[^>]+rel=["\']?stylesheet["\']?[^>]*href=["\']([^"\']+)', html, re.I)[:10]:
            try:
                texts.append(fetch(urllib.parse.urljoin(src, href)))
            except Exception as exc:  # noqa: BLE001
                print(f"(skipped stylesheet {href}: {exc})")
        return from_text(texts, a.top)
    p = Path(src)
    if p.suffix.lower() in (".pptx", ".potx", ".thmx", ".ppsx"):
        return from_office(p)
    if p.suffix.lower() in (".css", ".html", ".htm", ".svg", ".scss", ".less", ".json"):
        return from_text([p.read_text(encoding="utf-8", errors="replace")], a.top)
    print("Unsupported source. For PNG/JPG logos, view the image and propose colours, then confirm them.")
    return 2


if __name__ == "__main__":
    sys.exit(main())
