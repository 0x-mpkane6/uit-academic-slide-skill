"""Deck-spec loading, normalisation and validation.

The spec is a small JSON document (see ``references/deck-schema.md``) that an
agent writes from the report outline. Keeping it declarative is what makes the
output reproducible: same spec -> same deck.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

from . import theme

SLIDE_TYPES = {
    "title",
    "section",
    "agenda",
    "bullets",
    "two_column",
    "figure",
    "image_full",
    "table",
    "stats",
    "quote",
    "thanks",
}

_REQUIRED = {
    "title": ("title",),
    "section": ("title",),
    "agenda": ("title", "items"),
    "bullets": ("title",),
    "two_column": ("title",),
    "figure": ("image",),
    "image_full": ("image",),
    "table": ("columns", "rows"),
    "stats": ("items",),
    "quote": ("text",),
    "thanks": (),
}

_ASSETS_DIR = Path(__file__).resolve().parents[2] / "assets"
# One logo only: the cover is generic UIT, no parent-university or lab branding.
DEFAULT_LOGOS = {
    "uit": _ASSETS_DIR / "logos" / "uit-logo.png",
}
# Full-bleed photo behind the cover (UIT campus by default, overridable per deck).
DEFAULT_BACKGROUND = _ASSETS_DIR / "background" / "uit.webp"

IMAGE_EXT = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp", ".emf", ".wmf")


@dataclass
class DeckSpec:
    path: Path
    meta: dict
    slides: list[dict]
    issues: list[str] = field(default_factory=list)

    @property
    def base_dir(self) -> Path:
        return self.path.parent

    @property
    def geometry(self):
        geo = theme.get_geometry(self.meta.get("aspect", "16:9"))
        factor = float(self.meta.get("scale", 1.0) or 1.0)
        return theme.scaled(geo, factor) if factor != 1.0 else geo

    @property
    def page_number_mode(self) -> str:
        return str(self.meta.get("page_numbers", "n")).lower()

    @property
    def footer_text(self) -> str:
        return str(self.meta.get("footer", "") or "")

    def logo(self, which: str) -> Path | None:
        configured = (self.meta.get("logos") or {}).get(which)
        if configured:
            candidate = self.resolve(configured)
            if candidate and candidate.exists():
                return candidate
            issue = f"logo '{which}' not found: {configured}"
            if issue not in self.issues:
                self.issues.append(issue)
        default = DEFAULT_LOGOS.get(which)
        if default and default.exists():
            return default
        return None

    def background(self) -> Path | None:
        """Cover background photo: meta.background, then the bundled UIT campus."""
        configured = self.meta.get("background")
        if configured:
            candidate = self.resolve(configured)
            if candidate and candidate.exists():
                return candidate
            issue = f"background not found: {configured}"
            if issue not in self.issues:
                self.issues.append(issue)
        if DEFAULT_BACKGROUND.exists():
            return DEFAULT_BACKGROUND
        return None

    def resolve(self, ref: str | os.PathLike) -> Path | None:
        """Resolve an asset reference against the spec dir, then the CWD."""
        if not ref:
            return None
        path = Path(ref)
        if path.is_absolute():
            return path
        for candidate in (self.base_dir / path, Path.cwd() / path):
            if candidate.exists():
                return candidate.resolve()
        return self.base_dir / path


def load(path: str | os.PathLike) -> DeckSpec:
    spec_path = Path(path).resolve()
    if not spec_path.exists():
        raise FileNotFoundError(f"deck spec not found: {spec_path}")
    with spec_path.open("r", encoding="utf-8") as fh:
        raw = json.load(fh)

    meta = dict(raw.get("meta") or {})
    slides = list(raw.get("slides") or [])
    if not slides:
        raise ValueError("deck spec has no slides")

    spec = DeckSpec(path=spec_path, meta=meta, slides=slides)
    spec.issues.extend(validate(spec))
    return spec


def validate(spec: DeckSpec) -> list[str]:
    issues: list[str] = []
    # aspect ratio is resolved eagerly so a typo fails before any slide is drawn
    try:
        spec.geometry
    except ValueError as exc:
        issues.append(str(exc))

    if spec.page_number_mode not in {"n", "n/total", "none"}:
        issues.append("meta.page_numbers must be one of: n, n/total, none")

    # resolve the logo now so a broken path fails at load, not mid-build
    if spec.logo("uit") is None:
        issue = "no logo available for 'uit'"
        if issue not in spec.issues:
            spec.issues.append(issue)

    # same for the cover photo: a deck with a title slide must be able to draw it
    has_cover = any(slide.get("type") == "title" for slide in spec.slides)
    if has_cover and spec.background() is None:
        issue = "no background image available for the cover"
        if issue not in spec.issues:
            spec.issues.append(issue)

    for index, slide in enumerate(spec.slides, start=1):
        kind = slide.get("type")
        if kind not in SLIDE_TYPES:
            issues.append(f"slide {index}: unknown type {kind!r}")
            continue
        for key in _REQUIRED.get(kind, ()):
            if not slide.get(key):
                issues.append(f"slide {index} ({kind}): missing required field '{key}'")
        if kind in {"figure", "image_full"}:
            image = spec.resolve(slide.get("image", ""))
            if image is None or not image.exists():
                issues.append(f"slide {index} ({kind}): image not found: {slide.get('image')}")
            elif image.suffix.lower() not in IMAGE_EXT:
                issues.append(f"slide {index} ({kind}): unsupported image type {image.suffix}")
        if kind == "table":
            columns = slide.get("columns") or []
            for row_index, row in enumerate(slide.get("rows") or [], start=1):
                if len(row) != len(columns):
                    issues.append(
                        f"slide {index} (table): row {row_index} has {len(row)} cells, "
                        f"expected {len(columns)}"
                    )
        if kind in {"bullets", "two_column"}:
            blocks = [slide.get("bullets") or []]
            if kind == "two_column":
                blocks = [
                    (slide.get("left") or {}).get("bullets") or [],
                    (slide.get("right") or {}).get("bullets") or [],
                ]
            if all(not b for b in blocks):
                issues.append(f"slide {index} ({kind}): no bullets to render")
    return issues


def dump_example() -> dict:
    """Minimal valid deck, used by ``build_deck.py --init``."""
    return {
        "meta": {
            "aspect": "16:9",
            "course": "NT204 – Tên môn học",
            "page_numbers": "n",
        },
        "slides": [
            {
                "type": "title",
                "title": "Tên đồ án của nhóm",
                "subtitle": "Mô tả ngắn một dòng",
                "course": "NT204 – Tên môn học",
                "meta": ["TP. Hồ Chí Minh, năm 2026"],
            },
            {
                "type": "bullets",
                "header": "Background",
                "title": "Một slide nội dung",
                "bullets": ["Ý thứ nhất", "Ý thứ hai"],
            },
        ],
    }