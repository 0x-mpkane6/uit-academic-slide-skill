#!/usr/bin/env python
"""Build a UIT academic .pptx from a JSON deck spec.

Usage
-----
    python scripts/build_deck.py my_deck.json -o build/my_deck.pptx
    python scripts/build_deck.py --init my_deck.json      # write a starter spec
    python scripts/build_deck.py my_deck.json --outline    # print the plan only
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from uitslides import builder, spec as deck_spec  # noqa: E402


def _print_outline(spec: deck_spec.DeckSpec) -> None:
    geo = spec.geometry
    print(f"spec     : {spec.path}")
    print(f"aspect   : {geo.key}  ({geo.width:.3f} x {geo.height:.3f} in)")
    print(f"slides   : {len(spec.slides)}")
    print(f"numbers  : {spec.page_number_mode}")
    for index, slide in enumerate(spec.slides, start=1):
        title = slide.get("title") or slide.get("caption") or slide.get("text") or ""
        print(f"  {index:02d}  {slide.get('type', '?'):<11} {title}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build a UIT academic slide deck.")
    parser.add_argument("spec", nargs="?", help="path to the deck spec (.json)")
    parser.add_argument("-o", "--out", help="output .pptx path")
    parser.add_argument("--init", action="store_true", help="write a starter spec and exit")
    parser.add_argument("--outline", action="store_true", help="print the slide plan and exit")
    parser.add_argument("--json", action="store_true", help="machine-readable result on stdout")
    parser.add_argument("--strict", action="store_true", help="fail on warnings")
    args = parser.parse_args(argv)

    if not args.spec:
        parser.error("a deck spec path is required")

    target = Path(args.spec)

    if args.init:
        if target.exists():
            print(f"refusing to overwrite existing file: {target}", file=sys.stderr)
            return 2
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(deck_spec.dump_example(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"wrote starter spec: {target}")
        return 0

    loaded = deck_spec.load(target)
    if args.outline:
        _print_outline(loaded)
        return 0

    if loaded.issues:
        print("spec issues:", file=sys.stderr)
        for issue in loaded.issues:
            print(f"  - {issue}", file=sys.stderr)
        if args.strict:
            return 2

    out = Path(args.out) if args.out else Path("build") / (target.stem + ".pptx")
    try:
        result = builder.build(loaded, out)
    except FileNotFoundError as exc:
        # usually a relative image path resolved against the wrong directory;
        # the spec issue above already names the file, so fail without a traceback
        print(f"build failed: missing asset ({exc.filename})", file=sys.stderr)
        return 2

    if args.json:
        print(
            json.dumps(
                {
                    "pptx": str(result.path),
                    "slides": result.slide_count,
                    "issues": result.issues,
                    "warnings": result.warnings,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(f"built {result.path} ({result.slide_count} slides)")
        for warning in result.issues + result.warnings:
            print(f"  ! {warning}", file=sys.stderr)

    if args.strict and (result.issues or result.warnings):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())