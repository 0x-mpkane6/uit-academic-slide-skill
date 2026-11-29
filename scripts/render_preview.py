#!/usr/bin/env python
"""Render a .pptx to PNG/PDF so the deck can be checked without PowerPoint UI.

Windows: drives PowerPoint through COM (exact PowerPoint rendering, fonts and
fields are resolved). Anywhere else: falls back to LibreOffice if available.

    python scripts/render_preview.py build/deck.pptx              # PNG previews
    python scripts/render_preview.py build/deck.pptx --pdf         # PDF only
    python scripts/render_preview.py build/deck.pptx --both        # both
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

DEFAULT_WIDTH = 1600


def _find_soffice() -> str | None:
    for name in ("soffice", "soffice.exe", "libreoffice"):
        found = shutil.which(name)
        if found:
            return found
    for candidate in (
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    ):
        if Path(candidate).exists():
            return candidate
    return None


def _render_com(pptx: Path, out_dir: Path, width: int, want_png: bool, want_pdf: bool) -> list[Path]:
    try:
        import win32com.client  # type: ignore
    except ImportError as exc:  # pragma: no cover - windows only
        raise RuntimeError("pywin32 is required for PowerPoint rendering") from exc

    out_dir.mkdir(parents=True, exist_ok=True)
    app = win32com.client.DispatchEx("PowerPoint.Application")
    presentations = None
    try:
        try:
            app.Visible = True
        except Exception:
            pass
        presentations = app.Presentations
        pres = presentations.Open(str(pptx), 1, 0, 0)  # ReadOnly, Untitled=False, WithWindow=False
        produced: list[Path] = []
        try:
            if want_png:
                pres.Export(str(out_dir), "PNG", width)
                produced.extend(sorted(out_dir.glob("*")))
                produced = [p for p in produced if p.suffix.lower() == ".png"]
            if want_pdf:
                pdf_path = out_dir / (pptx.stem + ".pdf")
                pres.SaveAs(str(pdf_path), 32)  # ppSaveAsPDF
                produced.append(pdf_path)
        finally:
            pres.Close()
        return produced
    finally:
        # hide first: a visible instance sometimes survives Quit() and keeps the
        # .pptx locked, which then breaks the next build
        try:
            app.Visible = False
        except Exception:
            pass
        try:
            app.Quit()
        except Exception:
            pass
        del app


def _render_soffice(pptx: Path, out_dir: Path, want_png: bool, want_pdf: bool) -> list[Path]:
    soffice = _find_soffice()
    if not soffice:
        raise RuntimeError(
            "No renderer available: install PowerPoint (Windows) or LibreOffice."
        )
    out_dir.mkdir(parents=True, exist_ok=True)
    target = "pdf" if want_pdf or not want_png else "png"
    subprocess.run(
        [soffice, "--headless", "--convert-to", target, "--outdir", str(out_dir), str(pptx)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    return sorted(out_dir.glob(f"*.{target}"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render a deck to PNG/PDF previews.")
    parser.add_argument("pptx", help="path to the .pptx")
    parser.add_argument("-o", "--out", help="output directory (default: <pptx dir>/preview)")
    parser.add_argument("--width", type=int, default=DEFAULT_WIDTH, help="PNG width in px")
    parser.add_argument("--pdf", action="store_true", help="render a PDF")
    parser.add_argument("--both", action="store_true", help="render PNG and PDF")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)

    pptx = Path(args.pptx).resolve()
    if not pptx.exists():
        print(f"not found: {pptx}", file=sys.stderr)
        return 2
    out_dir = (Path(args.out) if args.out else pptx.parent / "preview").resolve()

    want_png = not args.pdf or args.both
    want_pdf = args.pdf or args.both

    try:
        if sys.platform.startswith("win"):
            produced = _render_com(pptx, out_dir, args.width, want_png, want_pdf)
        else:
            produced = _render_soffice(pptx, out_dir, want_png, want_pdf)
    except Exception as exc:  # pragma: no cover - environment dependent
        print(f"render failed: {exc}", file=sys.stderr)
        return 1

    if args.json:
        import json

        print(json.dumps([str(p) for p in produced], ensure_ascii=False, indent=2))
    else:
        print(f"rendered {len(produced)} file(s) into {out_dir}")
        for path in produced[:5]:
            print(f"  {path.name}")
        if len(produced) > 5:
            print(f"  ... {len(produced) - 5} more")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())