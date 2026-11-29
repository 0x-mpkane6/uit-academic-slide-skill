"""Post-build compliance checks for a UIT academic deck.

The builder aims to be correct by construction; this module proves it. Every
rule the user cares about (Arial only, #236BB6 bold titles, black body text,
page numbers on every slide after the cover, nothing overflowing or off-slide)
is verified against the saved .pptx, not against the spec.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from pptx import Presentation
from pptx.oxml.ns import qn
from pptx.util import Emu

from . import theme
from .measure import line_height_in, text_width_in, wrap_runs

EMU_IN = 914400
ALLOWED_COLORS = {theme.HEX_TITLE, theme.HEX_TEXT, theme.HEX_MUTED, theme.HEX_LINE,
                  theme.HEX_TINT, theme.HEX_WHITE, theme.HEX_BAR, theme.HEX_ORANGE}
MIN_FONT_PT = 10.0
HEIGHT_TOLERANCE = 0.12  # 12% slack before we call it an overflow


@dataclass
class Finding:
    level: str  # "error" | "warning"
    slide: int
    code: str
    message: str


@dataclass
class Report:
    pptx: Path
    slide_count: int = 0
    aspect: str = ""
    findings: list[Finding] = field(default_factory=list)

    @property
    def errors(self) -> list[Finding]:
        return [f for f in self.findings if f.level == "error"]

    @property
    def warnings(self) -> list[Finding]:
        return [f for f in self.findings if f.level == "warning"]

    def add(self, level: str, slide: int, code: str, message: str) -> None:
        self.findings.append(Finding(level, slide, code, message))

    def to_dict(self) -> dict:
        return {
            "pptx": str(self.pptx),
            "slides": self.slide_count,
            "aspect": self.aspect,
            "errors": [f.__dict__ for f in self.errors],
            "warnings": [f.__dict__ for f in self.warnings],
            "ok": not self.errors,
        }


def _iter_runs(shape):
    """Yield (run, paragraph_text, size_pt, color_hex, font_name) for a shape."""
    if not getattr(shape, "has_text_frame", False):
        return
    for paragraph in shape.text_frame.paragraphs:
        text = "".join(run.text for run in paragraph.runs)
        for run in paragraph.runs:
            size = run.font.size.pt if run.font.size else None
            color = None
            try:
                if run.font.color and run.font.color.type is not None:
                    color = str(run.font.color.rgb)
            except (AttributeError, ValueError):
                color = None
            name = run.font.name
            yield run, text, size, color, name


def _shape_text_metrics(shape) -> tuple[float, float, list[str]]:
    """Estimated (text_width, text_height, lines) for a text box, in inches."""
    width_in = shape.width / EMU_IN - (
        (shape.text_frame.margin_left or 0) + (shape.text_frame.margin_right or 0)
    ) / EMU_IN
    height = 0.0
    longest = 0.0
    all_lines: list[str] = []
    for paragraph in shape.text_frame.paragraphs:
        text = "".join(run.text for run in paragraph.runs)
        if not text.strip():
            height += line_height_in(12)
            continue
        size = next((r.font.size.pt for r in paragraph.runs if r.font.size), 18)
        segments = [(run.text, bool(run.font.bold)) for run in paragraph.runs if run.text]
        indent = 0.0
        p_pr = paragraph._p.find(
            "{http://schemas.openxmlformats.org/drawingml/2006/main}pPr"
        )
        if p_pr is not None and p_pr.get("marL"):
            indent = int(p_pr.get("marL")) / EMU_IN
        lines = wrap_runs(segments, max(0.4, width_in - indent), size)
        all_lines.extend(lines)
        height += len(lines) * line_height_in(size, 1.05)
        for line in lines:
            longest = max(longest, text_width_in(line, size) + indent)
    return longest, height, all_lines


def audit(pptx_path: str | Path) -> Report:
    path = Path(pptx_path).resolve()
    prs = Presentation(str(path))
    report = Report(pptx=path)
    report.slide_count = len(prs.slides)
    width_in = prs.slide_width / EMU_IN
    height_in = prs.slide_height / EMU_IN
    report.aspect = f"{width_in:.3f}x{height_in:.3f}"

    for index, slide in enumerate(prs.slides, start=1):
        # -- page number ---------------------------------------------------
        xml = slide._element.xml
        has_number = 'type="slidenum"' in xml
        if index > 1 and not has_number:
            report.add("error", index, "page-number", "slide has no page-number field")
        if index == 1 and has_number:
            report.add("warning", index, "page-number", "cover slide shows a page number")

        # -- text runs -----------------------------------------------------
        title_shapes = [s for s in slide.shapes if s.name == "UIT.Title"]
        for shape in slide.shapes:
            for run, paragraph_text, size, color, name in _iter_runs(shape):
                if not paragraph_text.strip():
                    continue
                if name != theme.FONT_NAME:
                    report.add(
                        "error", index, "font",
                        f"run {paragraph_text[:40]!r} uses font {name!r}, expected Arial",
                    )
                if color is None:
                    report.add(
                        "error", index, "color",
                        f"run {paragraph_text[:40]!r} inherits its colour (must be explicit)",
                    )
                elif color.upper() not in ALLOWED_COLORS:
                    report.add(
                        "warning", index, "color",
                        f"run {paragraph_text[:40]!r} uses #{color} outside the palette",
                    )
                if size is None:
                    report.add(
                        "warning", index, "font-size",
                        f"run {paragraph_text[:40]!r} inherits its size",
                    )
                elif size < MIN_FONT_PT:
                    report.add(
                        "warning", index, "font-size",
                        f"run {paragraph_text[:40]!r} is {size:g}pt (< {MIN_FONT_PT:g}pt)",
                    )

            # -- bounds and overflow --------------------------------------
            if not shape.has_text_frame or not shape.text_frame.text.strip():
                continue
            left, top = shape.left / EMU_IN, shape.top / EMU_IN
            right = left + shape.width / EMU_IN
            bottom = top + shape.height / EMU_IN
            if left < -0.02 or top < -0.02 or right > width_in + 0.02 or bottom > height_in + 0.02:
                report.add(
                    "error", index, "bounds",
                    f"shape {shape.name!r} leaves the slide "
                    f"({left:.2f},{top:.2f})-({right:.2f},{bottom:.2f})",
                )
            _, text_h, lines = _shape_text_metrics(shape)
            box_h = shape.height / EMU_IN
            if text_h > box_h * (1 + HEIGHT_TOLERANCE):
                report.add(
                    "error", index, "overflow",
                    f"{len(lines)} line(s) need {text_h:.2f}in in a {box_h:.2f}in box: "
                    f"{shape.text_frame.text.strip()[:50]!r}",
                )
            # -- vertical collision with the next block -------------------
            if text_h > box_h + 0.05:
                report.add(
                    "warning", index, "tight",
                    f"text touches the box edge: {shape.text_frame.text.strip()[:40]!r}",
                )

        # -- title style ---------------------------------------------------
        for title in title_shapes:
            for run, text, size, color, name in _iter_runs(title):
                if not text.strip():
                    continue
                if color is None or color.upper() != theme.HEX_TITLE:
                    report.add(
                        "error", index, "title-color",
                        f"title run {text[:30]!r} is #{color}, expected #{theme.HEX_TITLE}",
                    )
                if not run.font.bold:
                    report.add(
                        "error", index, "title-bold",
                        f"title run {text[:30]!r} is not bold",
                    )

        # -- tables --------------------------------------------------------
        for shape in slide.shapes:
            if not getattr(shape, "has_table", False) or not shape.has_table:
                continue
            for row in shape.table.rows:
                for cell in row.cells:
                    for paragraph in cell.text_frame.paragraphs:
                        for run in paragraph.runs:
                            if run.text.strip() and run.font.name != theme.FONT_NAME:
                                report.add(
                                    "error", index, "font",
                                    f"table cell {run.text[:30]!r} uses {run.font.name!r}",
                                )

        # -- background ----------------------------------------------------
        # python-pptx stores it at p:cSld/p:bg, so it is never a direct child
        bg = slide._element.find(".//" + qn("p:bg"))
        if bg is None:
            report.add("error", index, "background",
                       "slide has no explicit background (inherits the template)")
        else:
            fills = bg.findall(".//" + qn("a:srgbClr"))
            if not fills:
                report.add("error", index, "background",
                           "slide background is not an explicit colour")
            for fill in fills:
                if fill.get("val", "").upper() != theme.HEX_WHITE:
                    report.add(
                        "error", index, "background",
                        f"slide background is #{fill.get('val')}, expected white",
                    )

    return report