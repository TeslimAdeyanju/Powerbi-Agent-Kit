"""Validate every Power BI report in a project folder - for CI, pre-commit hooks, or a quick local check.

Usage:
    python check_project.py [project-root] [--style house|executive|analytical|operational]
                            [--fonts "Client Font"] [--strict]

Finds every *.Report folder (PBIR format) under the root, skipping .git and restyle backups, and runs
pbir-visuals/scripts/validate_pbir.py on each (with its .SemanticModel when it sits beside it).
Exit code 1 when any report has an ERROR, or with --strict when any has a WARN. Standard library only.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

VALIDATOR = Path(__file__).resolve().parents[2] / "pbir-visuals" / "scripts" / "validate_pbir.py"
SKIP = {".git", "node_modules", ".venv", "__pycache__"}


def find_reports(root: Path) -> list[Path]:
    found = []
    for p in sorted(root.rglob("*.Report")):
        if p.is_dir() and not SKIP & set(p.parts) and (p / "definition" / "pages").is_dir():
            found.append(p)
    return found


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", type=Path, nargs="?", default=Path.cwd())
    ap.add_argument("--style", default="house")
    ap.add_argument("--fonts")
    ap.add_argument("--strict", action="store_true", help="fail on warnings too")
    a = ap.parse_args()

    if not VALIDATOR.exists():
        print(f"ERROR: validator not found at {VALIDATOR}")
        return 2
    reports = find_reports(a.root)
    if not reports:
        print(f"No PBIR .Report folders under {a.root} - nothing to check.")
        return 0
    failed = False
    for rep in reports:
        cmd = [sys.executable, "-X", "utf8", str(VALIDATOR), str(rep), "--style", a.style]
        if a.fonts:
            cmd += ["--fonts", a.fonts]
        print(f"=== {rep.relative_to(a.root) if rep.is_relative_to(a.root) else rep}")
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        print(res.stdout.rstrip())
        if res.stderr.strip():
            print(res.stderr.rstrip())
        if res.returncode != 0 or (a.strict and "\nWARN " in "\n" + res.stdout):
            failed = True
    print(f"\n{len(reports)} report(s) checked - {'FAILED' if failed else 'passed'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
