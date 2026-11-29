#!/usr/bin/env python
"""Rebuild ``assets/logos/`` from the official UIT report templates.

The skill ships exactly one logo — the UIT emblem used on the cover — because the
deck must stay generic (no parent-university pair, no faculty/lab lockup). The
faculty emblem is optional and only written when ``--faculty`` is passed.

Provenance, checked by rendering page 1 of each template:

* ``uit-logo.png``      — UIT emblem, the large mark on the cover of
                          ``Template_Do_An_Mon_Hoc_VN.docx`` (``word/media/image1.png``)
* ``faculty-net.png``   — Khoa Mạng máy tính và Truyền thông emblem, the small
                          mark next to the faculty line in ``mau-bao-cao.docx``
                          (``word/media/image3.png``)

    python scripts/prepare_logos.py                      # UIT logo only
    python scripts/prepare_logos.py --with-faculty       # + faculty emblem
    python scripts/prepare_logos.py --uit path/to.docx --faculty path/to.docx
"""

from __future__ import annotations

import argparse
import io
import zipfile
from pathlib import Path

from PIL import Image, ImageChops

ASSETS = Path(__file__).resolve().parents[1] / "assets" / "logos"

DEFAULTS = {
    # official UIT report templates kept outside the skill repo
    "uit": (Path("d:/template/Template_Do_An_Mon_Hoc_VN.docx"), "word/media/image1.png"),
    "faculty": (Path("d:/template/mau-bao-cao.docx"), "word/media/image3.png"),
}

TARGETS = {"uit": "uit-logo.png", "faculty": "faculty-net.png"}


def _trim(image: Image.Image, pad_ratio: float = 0.02) -> Image.Image:
    """Crop fully transparent / fully white borders."""
    image = image.convert("RGBA")
    bbox = image.getchannel("A").getbbox()
    if bbox is None:
        rgb = image.convert("RGB")
        white = Image.new("RGB", rgb.size, (255, 255, 255))
        bbox = ImageChops.difference(rgb, white).getbbox()
    if not bbox:
        return image
    cropped = image.crop(bbox)
    pad = int(max(cropped.size) * pad_ratio)
    canvas = Image.new("RGBA", (cropped.width + 2 * pad, cropped.height + 2 * pad), (0, 0, 0, 0))
    canvas.paste(cropped, (pad, pad), cropped)
    return canvas


def extract(docx_path: Path, member: str) -> Image.Image:
    with zipfile.ZipFile(docx_path) as archive:
        data = archive.read(member)
    return Image.open(io.BytesIO(data))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uit", help=".docx containing the UIT logo")
    parser.add_argument("--faculty", help=".docx containing the faculty logo")
    parser.add_argument("--with-faculty", action="store_true",
                        help="also write the optional faculty emblem")
    parser.add_argument("--out", default=str(ASSETS))
    args = parser.parse_args(argv)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    sources = {"uit": DEFAULTS["uit"]}
    if args.uit:
        sources["uit"] = (Path(args.uit), DEFAULTS["uit"][1])
    if args.with_faculty or args.faculty:
        sources["faculty"] = DEFAULTS["faculty"]
        if args.faculty:
            sources["faculty"] = (Path(args.faculty), DEFAULTS["faculty"][1])

    exit_code = 0
    for key, (docx_path, member) in sources.items():
        if not docx_path.exists():
            print(f"skip {key}: source not found at {docx_path}")
            exit_code = 1
            continue
        logo = _trim(extract(docx_path, member))
        target = out_dir / TARGETS[key]
        logo.save(target, optimize=True)
        print(f"{key}: {docx_path.name} -> {target} ({logo.width}x{logo.height})")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())