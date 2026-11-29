"""Turns a deck spec into a .pptx in the UIT academic baseline style.

The builder only knows *style*; it never invents content. Every slide type is a
small deterministic function of the spec, which is what makes reruns stable and
lets the auditor re-measure the same numbers afterwards.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

from . import ooxml, theme
from .measure import line_height_in, shrink_sizes, text_width_in, wrap_text
from .spec import DeckSpec


@dataclass
class BuildResult:
    path: Path
    slide_count: int
    warnings: list[str] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)


def _norm_bullets(items) -> list[dict]:
    out = []
    for item in items or []:
        if isinstance(item, str):
            out.append({"lead": None, "text": item, "level": 0})
        elif isinstance(item, dict):
            out.append(
                {
                    "lead": item.get("lead"),
                    "text": item.get("text", "") or item.get("label", ""),
                    "level": int(item.get("level", 0) or 0),
                }
            )
        else:
            out.append({"lead": None, "text": str(item), "level": 0})
    return out


class DeckBuilder:
    def __init__(self, spec: DeckSpec, image_root: Path | None = None):
        self.spec = spec
        self.geo = spec.geometry
        self.prs = Presentation()
        self.prs.slide_width = Inches(self.geo.width)
        self.prs.slide_height = Inches(self.geo.height)
        self.warnings: list[str] = []
        self.image_root = image_root

    # -- primitives ---------------------------------------------------------

    def _new_slide(self):
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])  # blank
        fill = slide.background.fill
        fill.solid()
        fill.fore_color.rgb = theme.C_WHITE
        for shape in list(slide.shapes):
            if shape.is_placeholder:
                shape._element.getparent().remove(shape._element)
        return slide

    def _textbox(self, slide, x, y, w, h, anchor=MSO_ANCHOR.TOP, name="UIT.Text"):
        shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        shape.name = name
        tf = shape.text_frame
        tf.word_wrap = True
        tf.auto_size = MSO_AUTO_SIZE.NONE
        tf.margin_left = 0
        tf.margin_right = 0
        tf.margin_top = 0
        tf.margin_bottom = 0
        tf.vertical_anchor = anchor
        return tf

    @staticmethod
    def _run(paragraph, text, size, bold=False, color=theme.C_TEXT, italic=False):
        run = paragraph.add_run()
        run.text = text
        run.font.name = theme.FONT_NAME
        ooxml.set_run_fonts(run, theme.FONT_NAME)
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.italic = italic
        run.font.color.rgb = color
        return run

    def _rule(self, slide, x, y, width, thickness_pt=3.0, color=theme.C_RULE):
        height = thickness_pt / 72.0
        shape = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(width), Inches(height)
        )
        shape.fill.solid()
        shape.fill.fore_color.rgb = color
        shape.line.fill.background()
        shape.shadow.inherit = False
        return shape

    @staticmethod
    def _translucent_fill(shape, rgb, alpha_pct: int) -> None:
        """Solid fill with an alpha channel (a frosted-glass layer)."""
        shape.fill.solid()
        shape.fill.fore_color.rgb = rgb
        srgb = shape._element.find(".//" + qn("a:srgbClr"))
        if srgb is not None:
            alpha = srgb.makeelement(qn("a:alpha"), {"val": str(int(alpha_pct * 1000))})
            srgb.append(alpha)

    def _cover_picture(self, slide, path: Path) -> None:
        """Full-bleed cover photo, crop-filled to the slide aspect (cover mode)."""
        with Image.open(path) as im:
            im = im.convert("RGB")
            sw, sh = im.size
            target = self.geo.width / self.geo.height
            if sw / sh > target:  # image wider than the slide -> crop the sides
                new_w = int(sh * target)
                left = (sw - new_w) // 2
                im = im.crop((left, 0, left + new_w, sh))
            else:  # taller -> crop top and bottom
                new_h = int(sw / target)
                top = (sh - new_h) // 2
                im = im.crop((0, top, sw, top + new_h))
            buf = io.BytesIO()
            im.save(buf, format="PNG")
            buf.seek(0)
            slide.shapes.add_picture(
                buf, 0, 0, Inches(self.geo.width), Inches(self.geo.height)
            )

    def _fit_title(self, text: str, width: float | None = None) -> tuple[int, int]:
        width = width or self.geo.content_w
        for size in shrink_sizes(self.geo.title_size, self.geo.title_min):
            lines = wrap_text(text, width, size, bold=True)
            max_lines = max(1, int(self.geo.title_h // line_height_in(size)))
            if len(lines) <= max_lines:
                return size, len(lines)
        size = self.geo.title_min
        return size, len(wrap_text(text, width, size, bold=True))

    def _draw_title(self, slide, text: str, warn_key: str | None = None):
        # the UIT logo sits top-right, so the title column leaves it a gutter
        width = self.geo.content_w - theme.LOGO_H - 0.35
        size, lines = self._fit_title(text, width)
        text_h = lines * line_height_in(size)
        tf = self._textbox(
            slide, self.geo.margin_x, self.geo.title_top, width, text_h + 0.08,
            name="UIT.Title",
        )
        paragraph = tf.paragraphs[0]
        paragraph.line_spacing = 1.0
        paragraph.alignment = PP_ALIGN.LEFT
        self._run(paragraph, text, size, bold=True, color=theme.C_TITLE)
        # the accent rule spans the content column, like the UIT template
        self._rule(
            slide,
            self.geo.margin_x,
            self.geo.title_top + text_h + 0.14,
            self.geo.content_w,
        )

    def _draw_header(self, slide, data):
        """Top chrome: short English section tag (left) and the UIT logo (right)."""
        geo = self.geo
        tag = str(data.get("header") or data.get("title") or "")
        if tag:
            tf = self._textbox(
                slide, geo.margin_x, 0.18, geo.content_w - theme.LOGO_H - 0.4, 0.34,
                name="UIT.Header",
            )
            p = tf.paragraphs[0]
            p.line_spacing = 1.0
            self._run(p, tag, theme.HEADER_TAG_SIZE, bold=True, color=theme.C_ORANGE)
        logo = self.spec.logo("uit")
        if logo is not None:
            with Image.open(logo) as im:
                w, h = im.size
            logo_w = theme.LOGO_H * w / h
            slide.shapes.add_picture(
                str(logo), Inches(geo.content_right - logo_w), Inches(0.24),
                Inches(logo_w), Inches(theme.LOGO_H),
            )

    def _draw_bottom_bar(self, slide, index: int, total: int):
        """Bottom chrome: dark bar with the course (mã môn – tên môn) and the number."""
        geo = self.geo
        y = geo.height - theme.BAR_HEIGHT
        bar = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, 0, Inches(y), Inches(geo.width), Inches(theme.BAR_HEIGHT)
        )
        bar.name = "UIT.Bar"
        bar.fill.solid()
        bar.fill.fore_color.rgb = theme.C_BAR
        bar.line.fill.background()
        bar.shadow.inherit = False

        text = str(self.spec.meta.get("course") or self.spec.footer_text or "")
        if text:
            width = geo.content_w - 1.7
            size = theme.BAR_TEXT_SIZE
            while size > 10 and len(wrap_text(text, width, size)) > 1:
                size -= 1
            tf = self._textbox(
                slide, geo.margin_x, y, width, theme.BAR_HEIGHT,
                anchor=MSO_ANCHOR.MIDDLE, name="UIT.BarText",
            )
            p = tf.paragraphs[0]
            p.line_spacing = 1.0
            self._run(p, text, size, color=theme.C_WHITE)

        mode = self.spec.page_number_mode
        if mode != "none":
            width = 1.6
            tf = self._textbox(
                slide, geo.content_right - width, y, width, theme.BAR_HEIGHT,
                anchor=MSO_ANCHOR.MIDDLE, name="UIT.PageNumber",
            )
            paragraph = tf.paragraphs[0]
            paragraph.alignment = PP_ALIGN.RIGHT
            ooxml.set_slide_number_field(
                tf,
                current=index,
                total=total,
                size_pt=geo.page_size,
                color=theme.HEX_WHITE,
                fmt=mode,
            )
            paragraph.alignment = PP_ALIGN.RIGHT

    def _draw_note(self, slide, text: str, top: float, width: float, x: float | None = None):
        if not text:
            return
        tf = self._textbox(
            slide,
            self.geo.margin_x if x is None else x,
            top,
            width,
            0.4,
        )
        paragraph = tf.paragraphs[0]
        paragraph.line_spacing = 1.0
        self._run(paragraph, text, max(10, self.geo.footer_size + 1), color=theme.C_MUTED,
                  italic=True)

    # -- bullet blocks ------------------------------------------------------

    def _bullet_boxes(self, bullets: list[dict], size: int, width: float) -> list:
        from .measure import Block

        blocks = []
        for item in bullets:
            level = min(item.get("level", 0), 1)
            block_size = size if level == 0 else max(self.geo.body_min, round(size * 0.88))
            indent = 0.24 if level == 0 else 0.58
            blocks.append(
                Block(
                    text=item.get("text", ""),
                    lead=item.get("lead") or "",
                    size=block_size,
                    indent=indent,
                    space_after=9 if level == 0 else 6,
                    spacing=1.05,
                )
            )
        return blocks

    def _draw_bullets(self, slide, bullets: list[dict], x: float, y: float, width: float,
                      height: float, base_size: int | None = None, lead: str | None = None):
        from .measure import block_height_in

        base = base_size or self.geo.body_size
        lead_block = None
        if lead:
            lead_size = base
            lead_lines = wrap_text(lead, width, lead_size)
            lead_height = len(lead_lines) * line_height_in(lead_size, 1.05) + 0.18
            lead_block = (lead_size, lead_lines, lead_height)
            height -= lead_height
            if height < 0.8:
                height = 0.8

        chosen, blocks = base, []
        for size in shrink_sizes(base, self.geo.body_min):
            candidate = self._bullet_boxes(bullets, size, width)
            total, _ = block_height_in(candidate, width)
            chosen, blocks = size, candidate
            if total <= height:
                break
        else:
            used, _ = block_height_in(blocks, width)
            self.warnings.append(
                f"bullet block overflows by {used - height:.2f}in even at {chosen}pt"
            )

        cursor = y
        if lead_block:
            size, lines, lead_height = lead_block
            tf = self._textbox(slide, x, cursor, width, lead_height)
            paragraph = tf.paragraphs[0]
            paragraph.line_spacing = 1.05
            self._run(paragraph, lead, size, color=theme.C_TEXT)
            cursor += lead_height

        for item, block in zip(bullets, blocks):
            level = min(item.get("level", 0), 1)
            _, lines = block.measure(width)
            height_in = len(lines) * line_height_in(block.size, block.spacing)
            tf = self._textbox(slide, x, cursor, width, height_in + 0.02)
            paragraph = tf.paragraphs[0]
            paragraph.line_spacing = block.spacing
            ooxml.set_bullet(paragraph, char="•" if level == 0 else "–", indent_in=block.indent)
            if item.get("lead"):
                self._run(paragraph, item["lead"], block.size, bold=True, color=theme.C_TEXT)
                if item.get("text"):
                    self._run(paragraph, " " + item["text"], block.size, color=theme.C_TEXT)
            else:
                self._run(paragraph, item.get("text", ""), block.size, color=theme.C_TEXT)
            cursor += height_in + block.space_after / 72.0

    # -- slide types --------------------------------------------------------

    def _cover_field(self, data, key):
        """Cover value from the slide, falling back to meta.<key> (so a course
        name or an author list can be declared once for the whole deck)."""
        value = data.get(key)
        if value in (None, "", []):
            value = self.spec.meta.get(key)
        return value

    def _slide_title(self, slide, data, index, total):
        """Cover: the UIT campus photo full-bleed, one frosted panel on top.

        The panel carries only what the user asked for: school name, report
        title and course. No group, no authors, no lab branding. All text is
        black on the translucent white layer so it stays readable over any
        photo.
        """
        geo = self.geo
        school = self.spec.meta.get("school") or {}
        line1 = school.get("line1") or theme.DEFAULT_SCHOOL_LINE_1
        line2 = school.get("line2") or theme.DEFAULT_SCHOOL_LINE_2
        title = data.get("title", "")
        subtitle = data.get("subtitle")
        course = self._cover_field(data, "course")

        background = self.spec.background()
        if background is not None:
            self._cover_picture(slide, background)

        pad = 0.42
        panel_w = min(geo.width * 0.80, 11.0)
        inner_w = panel_w - 2 * pad
        wide = geo.width > 11

        def measure(factor: float) -> tuple[list[tuple], float]:
            s1 = max(12, int(theme.COVER_SCHOOL1_SIZE * factor))
            s2 = max(11, int(theme.COVER_SCHOOL2_SIZE * factor))
            t_size = max(20, int((theme.COVER_TITLE_SIZE if wide else theme.COVER_TITLE_SIZE - 4) * factor))
            sub_size = max(12, int(theme.COVER_SUB_SIZE * factor))
            course_size = max(11, int((theme.COVER_COURSE_SIZE if wide else theme.COVER_COURSE_SIZE - 2) * factor))
            meta_size = max(10, int(theme.COVER_META_SIZE * factor))

            blocks: list[tuple] = []
            total = 0.0

            def add(gap: float, lines: list[str], size: int, spacing: float, bold: bool) -> None:
                nonlocal total
                if lines:
                    total += gap + len(lines) * line_height_in(size, spacing)
                blocks.append((gap, lines, size, spacing, bold))

            add(0.00, wrap_text(line1, inner_w, s1, bold=True), s1, 1.0, True)
            add(0.06, wrap_text(line2, inner_w, s2) if line2 else [], s2, 1.0, False)
            add(0.26, wrap_text(title, inner_w, t_size, bold=True), t_size, 1.06, True)
            add(0.14, wrap_text(subtitle, inner_w, sub_size) if subtitle else [], sub_size, 1.0, False)
            add(0.30, wrap_text(str(course), inner_w, course_size, bold=True) if course else [], course_size, 1.05, True)
            meta_lines = [wrap_text(str(m), inner_w, meta_size) for m in (data.get("meta") or [])]
            meta_flat = [line for lines in meta_lines for line in lines]
            add(0.22, meta_flat, meta_size, 1.2, False)
            return blocks, total

        for factor in (1.0, 0.94, 0.88, 0.82, 0.76, 0.70, 0.64, 0.58):
            blocks, total = measure(factor)
            if total <= geo.height - 0.75:
                break

        panel_h = total + 2 * pad
        panel_x = (geo.width - panel_w) / 2
        panel_y = max(0.55, (geo.height - panel_h) / 2)
        panel = slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE, Inches(panel_x), Inches(panel_y),
            Inches(panel_w), Inches(panel_h),
        )
        panel.name = "UIT.Panel"
        try:
            panel.adjustments[0] = 0.055
        except Exception:
            pass
        self._translucent_fill(panel, theme.C_WHITE, theme.COVER_PANEL_ALPHA)
        panel.line.fill.background()
        panel.shadow.inherit = False

        cursor = panel_y + pad
        cx = panel_x + pad
        for gap, lines, size, spacing, bold in blocks:
            if not lines:
                continue
            cursor += gap
            box_h = len(lines) * line_height_in(size, spacing) + 0.04
            tf = self._textbox(slide, cx, cursor, inner_w, box_h)
            for i, line in enumerate(lines):
                p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                p.alignment = PP_ALIGN.CENTER
                p.line_spacing = spacing
                if line.strip():
                    self._run(p, line, size, bold=bold, color=theme.C_TEXT)
            cursor += len(lines) * line_height_in(size, spacing)

    def _slide_section(self, slide, data, index, total):
        geo = self.geo
        number = str(data.get("number") or "").strip()
        title = data.get("title", "")
        subtitle = data.get("subtitle")

        number_size = min(84, int(geo.title_size * 3.0))
        title_size = min(40, int(geo.title_size * 1.4))
        title_lines = wrap_text(title, geo.content_w * 0.92, title_size, bold=True)
        title_h = len(title_lines) * line_height_in(title_size)
        sub_size = geo.sub_size
        sub_lines = wrap_text(subtitle, geo.content_w * 0.9, sub_size) if subtitle else []
        sub_h = len(sub_lines) * line_height_in(sub_size)

        number_h = line_height_in(number_size) if number else 0.0
        total_h = 0.05 + 0.22 + number_h + 0.06 + title_h
        if subtitle:
            total_h += 0.20 + sub_h
        cursor = max(geo.body_top, (geo.height - total_h) / 2)

        self._rule(slide, geo.margin_x, cursor, 1.5)
        cursor += 0.05 + 0.22

        if number:
            tf = self._textbox(slide, geo.margin_x, cursor, geo.content_w, number_h + 0.05)
            p = tf.paragraphs[0]
            p.line_spacing = 1.0
            self._run(p, number, number_size, bold=True, color=theme.C_TITLE)
            cursor += number_h + 0.06

        tf = self._textbox(slide, geo.margin_x, cursor, geo.content_w * 0.92, title_h + 0.06,
                           name="UIT.Title")
        p = tf.paragraphs[0]
        p.line_spacing = 1.0
        self._run(p, title, title_size, bold=True, color=theme.C_TITLE)
        cursor += title_h

        if subtitle:
            cursor += 0.20
            tf = self._textbox(slide, geo.margin_x, cursor, geo.content_w * 0.9, sub_h + 0.06)
            p = tf.paragraphs[0]
            p.line_spacing = 1.0
            self._run(p, subtitle, sub_size, color=theme.C_TEXT)

    def _slide_agenda(self, slide, data, index, total):
        geo = self.geo
        self._draw_title(slide, data.get("title", ""), "agenda")
        items = data.get("items") or []
        normalized = []
        for item in items:
            if isinstance(item, str):
                normalized.append({"title": item, "desc": None})
            else:
                normalized.append(
                    {"title": item.get("title", ""), "desc": item.get("desc") or item.get("text")}
                )
        columns = 2 if len(normalized) >= 4 else 1
        rows = (len(normalized) + columns - 1) // columns
        gutter = geo.gutter
        col_w = (geo.content_w - gutter * (columns - 1)) / columns
        row_h = min(1.15 if geo.width > 11 else 1.0, geo.body_h / max(rows, 1))

        for position, item in enumerate(normalized):
            col = position // rows
            row = position % rows
            x = geo.margin_x + col * (col_w + gutter)
            y = geo.body_top + row * row_h
            number_size = max(14, int(geo.body_size * 0.95))
            tf = self._textbox(slide, x, y, 0.62, 0.34)
            p = tf.paragraphs[0]
            p.line_spacing = 1.0
            self._run(p, f"{position + 1:02d}", number_size, bold=True, color=theme.C_TITLE)

            title_size = max(14, int(geo.body_size * 0.95))
            tf = self._textbox(slide, x + 0.62, y, col_w - 0.62, 0.34)
            p = tf.paragraphs[0]
            p.line_spacing = 1.0
            self._run(p, item["title"], title_size, bold=True, color=theme.C_TEXT)
            if item["desc"]:
                desc_size = max(11, int(geo.body_size * 0.75))
                lines = wrap_text(item["desc"], col_w - 0.62, desc_size)
                height = len(lines) * line_height_in(desc_size)
                tf = self._textbox(slide, x + 0.62, y + 0.36, col_w - 0.62, height + 0.03)
                p = tf.paragraphs[0]
                p.line_spacing = 1.0
                self._run(p, item["desc"], desc_size, color=theme.C_MUTED)

    def _slide_bullets(self, slide, data, index, total):
        geo = self.geo
        self._draw_title(slide, data.get("title", ""), "bullets")
        note = data.get("note")
        height = geo.body_h - (0.42 if note else 0)
        bullets = _norm_bullets(data.get("bullets"))
        self._draw_bullets(
            slide, bullets, geo.margin_x, geo.body_top, geo.content_w, height,
            lead=data.get("lead"),
        )
        if note:
            self._draw_note(slide, note, geo.body_bottom - 0.28, geo.content_w)

    def _slide_two_column(self, slide, data, index, total):
        geo = self.geo
        self._draw_title(slide, data.get("title", ""), "two_column")
        gutter = geo.gutter
        col_w = (geo.content_w - gutter) / 2
        for col, key in enumerate(("left", "right")):
            column = data.get(key) or {}
            x = geo.margin_x + col * (col_w + gutter)
            cursor = geo.body_top
            heading = column.get("heading")
            if heading:
                size = geo.sub_size
                tf = self._textbox(slide, x, cursor, col_w, 0.4)
                p = tf.paragraphs[0]
                p.line_spacing = 1.0
                run = self._run(p, heading, size, bold=True, color=theme.C_TITLE)
                ooxml.set_character_spacing(run, 0.4)
                cursor += 0.44
            bullets = _norm_bullets(column.get("bullets"))
            if bullets:
                self._draw_bullets(
                    slide, bullets, x, cursor, col_w, geo.body_bottom - cursor,
                )
            elif column.get("text"):
                lines = wrap_text(column["text"], col_w, geo.body_size)
                height = len(lines) * line_height_in(geo.body_size)
                tf = self._textbox(slide, x, cursor, col_w, height + 0.05)
                p = tf.paragraphs[0]
                p.line_spacing = 1.05
                self._run(p, column["text"], geo.body_size, color=theme.C_TEXT)

    def _place_picture(self, slide, path: Path, x, y, w, h):
        with Image.open(path) as im:
            iw, ih = im.size
        ratio = min(w / iw, h / ih) if iw and ih else 1.0
        draw_w, draw_h = iw * ratio, ih * ratio
        left = x + (w - draw_w) / 2
        top = y + (h - draw_h) / 2
        slide.shapes.add_picture(
            str(path), Inches(left), Inches(top), Inches(draw_w), Inches(draw_h)
        )
        return left, top, draw_w, draw_h

    def _slide_figure(self, slide, data, index, total):
        geo = self.geo
        title = data.get("title") or data.get("heading")
        if title:
            self._draw_title(slide, title, "figure")

        image = self.spec.resolve(data.get("image", ""))
        caption = data.get("caption")
        side = _norm_bullets(data.get("side_bullets"))
        caption_h = 0.34 if caption else 0.0
        area_h = geo.body_h - caption_h - (0.12 if caption else 0)
        area_y = geo.body_top

        if side:
            gutter = geo.gutter
            image_w = geo.content_w * 0.62
            text_x = geo.margin_x + image_w + gutter
            text_w = geo.content_w - image_w - gutter
            self._place_picture(slide, image, geo.margin_x, area_y, image_w, area_h)
            self._draw_bullets(slide, side, text_x, area_y + 0.05, text_w, area_h - 0.1,
                               base_size=max(geo.body_min, geo.body_size - 3))
        else:
            self._place_picture(slide, image, geo.margin_x, area_y, geo.content_w, area_h)

        if caption:
            tf = self._textbox(slide, geo.margin_x, area_y + area_h + 0.10, geo.content_w, 0.3)
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            p.line_spacing = 1.0
            self._run(p, caption, max(10, geo.footer_size + 2), color=theme.C_MUTED)

    def _slide_image_full(self, slide, data, index, total):
        self._slide_figure(slide, {**data, "side_bullets": []}, index, total)

    def _slide_table(self, slide, data, index, total):
        geo = self.geo
        if data.get("title"):
            self._draw_title(slide, data["title"], "table")
        columns = [str(c) for c in (data.get("columns") or [])]
        rows = [[str(c) for c in row] for row in (data.get("rows") or [])]
        note = data.get("note")
        pad_x, pad_y = 0.10, 0.06
        avail_h = geo.body_h - (0.42 if note else 0)

        weights = data.get("col_widths")
        if weights and len(weights) == len(columns):
            total_w = sum(float(w) for w in weights) or 1.0
            widths = [geo.content_w * float(w) / total_w for w in weights]
        else:
            natural = []
            probe = geo.table_size
            for col_index in range(len(columns)):
                cells = [columns[col_index]] + [r[col_index] for r in rows if col_index < len(r)]
                natural.append(max(text_width_in(c, probe, bold=(i == 0)) for i, c in enumerate(cells)))
            natural = [max(0.9, w + 2 * pad_x) for w in natural]
            total = sum(natural) or 1.0
            if total < geo.content_w:
                # stretch to the full text column so tables never look shrink-wrapped
                extra = geo.content_w - total
                widths = [w + extra * (w / total) for w in natural]
            else:
                scale = geo.content_w / total
                widths = [w * scale for w in natural]

        chosen = geo.table_min
        heights: list[float] = []
        for size in shrink_sizes(geo.table_size, geo.table_min):
            heights = []
            for row in [columns] + rows:
                needed = 0
                for cell, width in zip(row, widths):
                    lines = wrap_text(cell, max(0.4, width - 2 * pad_x), size,
                                      bold=(row is columns))
                    needed = max(needed, len(lines))
                heights.append(needed * line_height_in(size, 1.0) + 2 * pad_y)
            chosen = size
            if sum(heights) <= avail_h:
                break
        if sum(heights) > avail_h:
            self.warnings.append(
                f"table needs {sum(heights):.2f}in but only {avail_h:.2f}in available at {chosen}pt"
            )

        shape = slide.shapes.add_table(
            len(rows) + 1, len(columns), Inches(geo.margin_x), Inches(geo.body_top),
            Inches(geo.content_w), Inches(sum(heights)),
        )
        table = shape.table
        for col_index, width in enumerate(widths):
            table.columns[col_index].width = Inches(width)
        for row_index, height in enumerate(heights):
            table.rows[row_index].height = Inches(height)

        for row_index, row in enumerate([columns] + rows):
            is_header = row_index == 0
            for col_index, cell_text in enumerate(row):
                cell = table.cell(row_index, col_index)
                cell.margin_left = Inches(pad_x)
                cell.margin_right = Inches(pad_x)
                cell.margin_top = Inches(pad_y)
                cell.margin_bottom = Inches(pad_y)
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                cell.fill.solid()
                cell.fill.fore_color.rgb = theme.C_TINT if is_header else theme.C_WHITE
                ooxml.set_cell_border(cell, "LRTB", theme.HEX_LINE, 0.75)
                tf = cell.text_frame
                tf.word_wrap = True
                paragraph = tf.paragraphs[0]
                paragraph.line_spacing = 1.0
                align = data.get("align")
                if is_header:
                    paragraph.alignment = PP_ALIGN.CENTER
                elif align == "center":
                    paragraph.alignment = PP_ALIGN.CENTER
                self._run(
                    paragraph,
                    cell_text,
                    chosen,
                    bold=is_header,
                    color=theme.C_TITLE if is_header else theme.C_TEXT,
                )
        if note:
            self._draw_note(slide, note, geo.body_bottom - 0.28, geo.content_w)

    def _slide_stats(self, slide, data, index, total):
        geo = self.geo
        self._draw_title(slide, data.get("title", ""), "stats")
        items = data.get("items") or []
        if not items:
            return
        cursor = geo.body_top
        lead = data.get("lead")
        if lead:
            lines = wrap_text(lead, geo.content_w * 0.9, geo.body_size)
            height = len(lines) * line_height_in(geo.body_size)
            tf = self._textbox(slide, geo.margin_x, cursor, geo.content_w * 0.9, height + 0.05)
            p = tf.paragraphs[0]
            p.line_spacing = 1.05
            self._run(p, lead, geo.body_size, color=theme.C_TEXT)
            cursor += height + 0.32

        count = min(len(items), 4)
        gutter = geo.gutter * 0.8
        card_w = (geo.content_w - gutter * (count - 1)) / count
        available = geo.body_bottom - cursor - 0.2
        card_h = min(available, 2.9)
        cursor += max(0.0, (available - card_h) * 0.35)
        for position, item in enumerate(items[:count]):
            x = geo.margin_x + position * (card_w + gutter)
            card = slide.shapes.add_shape(
                MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(cursor), Inches(card_w), Inches(card_h)
            )
            card.fill.solid()
            card.fill.fore_color.rgb = theme.C_WHITE
            card.line.color.rgb = theme.C_LINE
            card.line.width = Pt(1)
            card.shadow.inherit = False
            card.adjustments[0] = 0.06

            value_size = min(40, int(card_h * 16))
            label_size = max(12, int(geo.body_size * 0.8))
            desc = item.get("desc")
            desc_size = max(10, int(geo.body_size * 0.65))
            desc_lines = wrap_text(desc, card_w - 0.3, desc_size) if desc else []

            group_h = line_height_in(value_size) + 0.08 + line_height_in(label_size)
            if desc_lines:
                group_h += 0.20 + len(desc_lines) * line_height_in(desc_size)
            y = cursor + max(0.15, (card_h - group_h) / 2)

            tf = self._textbox(slide, x + 0.12, y, card_w - 0.24, line_height_in(value_size) + 0.04)
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            p.line_spacing = 1.0
            self._run(p, str(item.get("value", "")), value_size, bold=True, color=theme.C_TITLE)
            y += line_height_in(value_size) + 0.08

            tf = self._textbox(slide, x + 0.12, y, card_w - 0.24, line_height_in(label_size) + 0.04)
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            p.line_spacing = 1.0
            self._run(p, str(item.get("label", "")), label_size, bold=True, color=theme.C_TEXT)
            y += line_height_in(label_size)

            if desc_lines:
                y += 0.20
                tf = self._textbox(
                    slide, x + 0.15, y, card_w - 0.3,
                    len(desc_lines) * line_height_in(desc_size) + 0.04,
                )
                p = tf.paragraphs[0]
                p.alignment = PP_ALIGN.CENTER
                p.line_spacing = 1.0
                self._run(p, desc, desc_size, color=theme.C_MUTED)

    def _slide_quote(self, slide, data, index, total):
        geo = self.geo
        text = data.get("text", "")
        author = data.get("author")
        source = data.get("source")
        size = int(geo.title_size * 0.85)
        for candidate in shrink_sizes(size, max(16, geo.body_min + 2)):
            lines = wrap_text(text, geo.content_w - 0.9, candidate, italic=True)
            height = len(lines) * line_height_in(candidate, 1.15)
            if height <= geo.body_h - 1.0:
                size = candidate
                break
        lines = wrap_text(text, geo.content_w - 0.9, size, italic=True)
        height = len(lines) * line_height_in(size, 1.15)
        cursor = max(geo.body_top, (geo.height - height) / 2 - 0.4)

        bar = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, Inches(geo.margin_x), Inches(cursor),
            Inches(0.06), Inches(min(height + 0.2, geo.body_h)),
        )
        bar.fill.solid()
        bar.fill.fore_color.rgb = theme.C_RULE
        bar.line.fill.background()
        bar.shadow.inherit = False

        tf = self._textbox(slide, geo.margin_x + 0.36, cursor, geo.content_w - 0.6, height + 0.1)
        p = tf.paragraphs[0]
        p.line_spacing = 1.15
        self._run(p, text, size, italic=True, color=theme.C_TEXT)
        cursor += height + 0.2

        signature = " – ".join([part for part in (author, source) if part])
        if signature:
            tf = self._textbox(slide, geo.margin_x + 0.36, cursor, geo.content_w - 0.6, 0.4)
            p = tf.paragraphs[0]
            p.line_spacing = 1.0
            self._run(p, signature, max(12, int(geo.body_size * 0.8)), color=theme.C_MUTED)

    def _slide_thanks(self, slide, data, index, total):
        geo = self.geo
        title = data.get("title") or "Xin cảm ơn"
        subtitle = data.get("subtitle") or "Câu hỏi & thảo luận"
        contact = [str(c) for c in (data.get("contact") or [])]

        size = int(geo.title_size * 1.5)
        lines = wrap_text(title, geo.content_w * 0.9, size, bold=True)
        height = len(lines) * line_height_in(size)
        total_h = height + 0.3 + 0.45 + 0.18 + 0.2 + len(contact) * 0.3
        cursor = max(geo.body_top - 0.3, (geo.height - total_h) / 2)

        tf = self._textbox(slide, geo.margin_x, cursor, geo.content_w, height + 0.06,
                           name="UIT.Title")
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        p.line_spacing = 1.0
        self._run(p, title, size, bold=True, color=theme.C_TITLE)
        cursor += height + 0.3

        tf = self._textbox(slide, geo.margin_x, cursor, geo.content_w, 0.45)
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        p.line_spacing = 1.0
        self._run(p, subtitle, geo.sub_size, color=theme.C_TEXT)
        cursor += 0.45 + 0.18

        rule_w = 2.0 if geo.width > 11 else 1.6
        self._rule(slide, geo.width / 2 - rule_w / 2, cursor, rule_w, 3.0)
        cursor += 0.05 + 0.2

        for line in contact:
            tf = self._textbox(slide, geo.margin_x, cursor, geo.content_w, 0.3)
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            p.line_spacing = 1.0
            self._run(p, line, max(11, int(geo.body_size * 0.78)), color=theme.C_MUTED)
            cursor += 0.3

    # -- orchestration ------------------------------------------------------

    def build(self, out_path: str | Path) -> BuildResult:
        total = len(self.spec.slides)
        handlers = {
            "title": self._slide_title,
            "section": self._slide_section,
            "agenda": self._slide_agenda,
            "bullets": self._slide_bullets,
            "two_column": self._slide_two_column,
            "figure": self._slide_figure,
            "image_full": self._slide_image_full,
            "table": self._slide_table,
            "stats": self._slide_stats,
            "quote": self._slide_quote,
            "thanks": self._slide_thanks,
        }
        for index, data in enumerate(self.spec.slides, start=1):
            slide = self._new_slide()
            handler = handlers.get(data.get("type"))
            if handler is None:
                self.warnings.append(f"slide {index}: skipped unknown type {data.get('type')!r}")
                continue
            handler(slide, data, index, total)
            if data.get("type") != "title":
                # content slides get the chrome: English tag + logo on top,
                # dark bar with the course and the page number at the bottom
                self._draw_header(slide, data)
                self._draw_bottom_bar(slide, index, total)
            notes = data.get("notes")
            if notes:
                slide.notes_slide.notes_text_frame.text = str(notes)

        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        self.prs.save(str(out))
        return BuildResult(
            path=out,
            slide_count=len(self.prs.slides),
            warnings=self.warnings,
            issues=list(self.spec.issues),
        )


def build(spec: DeckSpec, out_path: str | Path) -> BuildResult:
    return DeckBuilder(spec).build(out_path)