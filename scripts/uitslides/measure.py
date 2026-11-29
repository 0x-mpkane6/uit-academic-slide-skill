"""Arial text measurement so text can be fitted before PowerPoint ever sees it.

python-pptx cannot lay text out, so the builder measures with the real Arial
metrics (Pillow + the system font files) and shrinks type until the block fits
its box. The auditor reuses the same functions to detect overflow afterwards.
"""

from __future__ import annotations

import functools
import os
import re
import sys
from dataclasses import dataclass, field

from PIL import ImageFont

# pixels per point used for measuring; higher = more precise, slower
_SCALE = 4
_PX_PER_INCH = 72 * _SCALE

_FONT_FILES = {
    ("regular", False): ("arial.ttf",),
    ("bold", False): ("arialbd.ttf",),
    ("italic", False): ("ariali.ttf",),
    ("bold-italic", False): ("arialbi.ttf",),
}


def _font_candidates(style: str) -> list[str]:
    windir = os.environ.get("WINDIR", r"C:\Windows")
    names = _FONT_FILES.get((style, False), ("arial.ttf",))
    paths = [os.path.join(windir, "Fonts", n) for n in names]
    paths += [f"/Library/Fonts/Arial{'' if style == 'regular' else ' Bold'}.ttf"]
    paths += ["/usr/share/fonts/truetype/msttcorefonts/%s" % n for n in names]
    return paths


@functools.lru_cache(maxsize=128)
def _font(size_pt: float, bold: bool, italic: bool = False) -> ImageFont.FreeTypeFont:
    style = _style_name(bold, italic)
    for path in _font_candidates(style):
        if os.path.exists(path):
            return ImageFont.truetype(path, max(1, int(round(size_pt * _SCALE))))
    # Fall back to Pillow's bundled bitmap font: measurement stays conservative.
    return ImageFont.load_default()


def _style_name(bold: bool, italic: bool) -> str:
    if bold and italic:
        return "bold-italic"
    if bold:
        return "bold"
    if italic:
        return "italic"
    return "regular"


def text_width_in(text: str, size_pt: float, bold: bool = False, italic: bool = False) -> float:
    """Rendered width of a single line, in inches."""
    if not text:
        return 0.0
    font = _font(size_pt, bold, italic)
    return font.getlength(text) / _PX_PER_INCH


def line_height_in(size_pt: float, spacing: float = 1.0) -> float:
    """Height of one text line at ``size_pt`` (Arial ascent+descent+leading)."""
    return size_pt * 1.22 * spacing / 72.0


def wrap_text(
    text: str,
    width_in: float,
    size_pt: float,
    bold: bool = False,
    italic: bool = False,
) -> list[str]:
    """Greedy word wrap for a single style, in real Arial metrics.

    Delegates to :func:`wrap_runs` on purpose: the builder and the auditor must
    break lines in exactly the same place, or text the builder thinks fits is
    reported as an overflow. Summing token widths is marginally more
    conservative than measuring one string, because kerning across a space is
    not applied — a hair of extra margin, never a missing line.
    """
    if width_in <= 0:
        return [text]
    return wrap_runs([(text, bold)], width_in, size_pt, italic)


@dataclass
class Block:
    """A paragraph to be laid out: text plus the styling that affects height."""

    text: str
    size: int
    bold: bool = False
    italic: bool = False
    indent: float = 0.0
    space_before: float = 0.0
    space_after: float = 0.0
    spacing: float = 1.0
    lead: str = ""  # bold inline prefix ("Thuật ngữ:")

    def segments(self) -> list[tuple[str, bool]]:
        if self.lead:
            return [(self.lead, True), (" ", False), (self.text, False)]
        return [(self.text, self.bold)]

    def measure(self, width_in: float) -> tuple[float, list[str]]:
        usable = width_in - self.indent
        lines = wrap_runs(self.segments(), usable, self.size, self.italic)
        height = len(lines) * line_height_in(self.size, self.spacing)
        return height, lines


def wrap_runs(
    segments: list[tuple[str, bool]],
    width_in: float,
    size_pt: float,
    italic: bool = False,
) -> list[str]:
    """Word wrap across mixed bold/regular runs (bold leads are wider)."""
    tokens: list[tuple[str, bool]] = []
    for text, bold in segments:
        if not text:
            continue
        for match in re.finditer(r"\s+|\S+", text):
            chunk = match.group(0)
            if chunk.isspace():
                # a separator belongs to the token before it, so a bold lead keeps
                # the space that follows it in the measured width
                if tokens:
                    previous, previous_bold = tokens[-1]
                    tokens[-1] = (previous + " ", previous_bold)
                continue
            tokens.append((chunk, bold))
    if not tokens:
        return [""]

    lines: list[str] = []
    current = ""
    current_w = 0.0
    for token, bold in tokens:
        token_w = text_width_in(token, size_pt, bold, italic)
        if current and current_w + token_w > width_in:
            lines.append(current.rstrip())
            current, current_w = token, token_w
        else:
            current += token
            current_w += token_w
        # a single token wider than the column: hard-break it
        while current_w > width_in and len(current.strip()) > 1:
            cut = len(current.rstrip()) - 1
            while cut > 1 and text_width_in(current[:cut], size_pt, bold, italic) > width_in:
                cut -= 1
            lines.append(current[:cut])
            current = current[cut:]
            current_w = text_width_in(current, size_pt, bold, italic)
    if current.strip():
        lines.append(current.rstrip())
    return lines or [""]


def block_height_in(blocks: list[Block], width_in: float) -> tuple[float, list[list[str]]]:
    """Total height of a stack of blocks (space before/after included)."""
    total = 0.0
    wrapped: list[list[str]] = []
    for i, block in enumerate(blocks):
        height, lines = block.measure(width_in)
        total += height + block.space_after / 72.0
        if i > 0:
            total += block.space_before / 72.0
        wrapped.append(lines)
    return total, wrapped


def fit_scale(
    make_blocks,
    width_in: float,
    height_in: float,
    sizes: list[int],
) -> tuple[int, list[Block], list[list[str]], bool]:
    """Pick the largest size whose wrapped block stack fits ``height_in``.

    ``make_blocks(size)`` must return the block list for a candidate size.
    Returns ``(size, blocks, wrapped_lines, fits)``; ``fits`` is False when even
    the smallest candidate overflows (the auditor reports this as an error).
    """
    last: tuple[int, list[Block], list[list[str]]] | None = None
    for size in sizes:
        blocks = make_blocks(size)
        total, wrapped = block_height_in(blocks, width_in)
        last = (size, blocks, wrapped)
        if total <= height_in:
            return size, blocks, wrapped, True
    assert last is not None
    return last[0], last[1], last[2], False


def shrink_sizes(base: int, minimum: int, step: int = 1) -> list[int]:
    """Descending candidate sizes from ``base`` down to ``minimum``."""
    if base <= minimum:
        return [max(1, base)]
    return list(range(base, minimum - 1, -step))


def stderr(msg: str) -> None:
    print(msg, file=sys.stderr)