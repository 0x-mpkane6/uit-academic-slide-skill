#!/usr/bin/env python
"""Extract an ordered text + figure outline from a report (.pdf / .docx).

    python scripts/extract_source.py report.pdf
    python scripts/extract_source.py report.docx -o build/report_source
    python scripts/extract_source.py report.pdf --json

Writes ``source.md`` (headings kept, figures inlined where they appear),
``figures/`` and ``manifest.json``. Slide writing happens after this step, on
top of the markdown — never on top of the raw PDF.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from uitslides import extract as extractor  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Extract report text and figures.")
    parser.add_argument("source", help="report file (.pdf or .docx)")
    parser.add_argument("-o", "--out", help="output directory")
    parser.add_argument("--max-figures", type=int, default=40, help="cap on extracted images")
    parser.add_argument("--skip-pages", default="",
                        help="pages to drop, e.g. 1-5 (cover, thanks, TOC)")
    parser.add_argument("--json", action="store_true", help="machine-readable result")
    args = parser.parse_args(argv)

    try:
        result = extractor.extract(args.source, args.out, max_figures=args.max_figures,
                                   skip_pages=args.skip_pages)
    except Exception as exc:
        print(f"extract failed: {exc}", file=sys.stderr)
        return 1

    manifest = result.to_dict()
    manifest_path = Path(result.out_dir) / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")

    if args.json:
        print(json.dumps(manifest, ensure_ascii=False, indent=2))
        return 0

    words = len(result.markdown.split())
    print(f"source : {result.source}")
    print(f"output : {result.out_dir}")
    print(f"text   : ~{words} words, {len(result.markdown):,} chars"
          + (f", {result.pages} pages" if result.pages else ""))
    print(f"heads  : {len(result.headings)} heading(s)")
    for heading in result.headings[:12]:
        print(f"   - {heading[:80]}")
    if len(result.headings) > 12:
        print(f"   ... {len(result.headings) - 12} more")
    print(f"figures: {len(result.figures)}")
    for figure in result.figures[:10]:
        print(f"   - {figure.id}  {figure.width}x{figure.height}"
              + (f"  (p.{figure.page})" if figure.page else "")
              + f"  {figure.path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())