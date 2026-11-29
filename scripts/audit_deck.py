#!/usr/bin/env python
"""Verify a built deck against the UIT academic baseline.

    python scripts/audit_deck.py build/deck.pptx
    python scripts/audit_deck.py build/deck.pptx --json
    python scripts/audit_deck.py build/deck.pptx --strict   # warnings also fail

Checks: Arial only, explicit colours from the palette, #236BB6 bold titles,
page numbers after the cover, white background, text overflow, shapes off-slide.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from uitslides.audit import audit  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit a UIT academic deck.")
    parser.add_argument("pptx", help="path to the .pptx")
    parser.add_argument("--json", action="store_true", help="machine-readable report")
    parser.add_argument("--strict", action="store_true", help="treat warnings as failures")
    args = parser.parse_args(argv)

    path = Path(args.pptx)
    if not path.exists():
        print(f"not found: {path}", file=sys.stderr)
        return 2

    report = audit(path)
    if args.json:
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(f"{path}  ({report.slide_count} slides, {report.aspect} in)")
        if not report.findings:
            print("  OK - no findings")
        for finding in report.findings:
            print(f"  [{finding.level:<7}] slide {finding.slide:>2}  {finding.code:<12} "
                  f"{finding.message}")
        print(f"  {len(report.errors)} error(s), {len(report.warnings)} warning(s)")

    if report.errors:
        return 1
    if args.strict and report.warnings:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())