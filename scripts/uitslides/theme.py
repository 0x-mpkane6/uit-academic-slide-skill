"""Single source of truth for the UIT academic slide style.

Everything visual (font, colours, geometry, type sizes) lives here so the
builder, the auditor and the docs cannot drift apart.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from pptx.dml.color import RGBColor

# --- Brand / typography tokens -------------------------------------------------

FONT_NAME = "Arial"  # the only typeface allowed in the deck

C_TITLE = RGBColor(0x23, 0x6B, 0xB6)  # #236BB6 - every slide title
C_TEXT = RGBColor(0x00, 0x00, 0x00)  # body copy is plain black
C_MUTED = RGBColor(0x59, 0x59, 0x59)  # captions, page numbers, footer
C_RULE = RGBColor(0x23, 0x6B, 0xB6)  # accent rule under the title
C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
C_LINE = RGBColor(0xD0, 0xD7, 0xDE)  # table grid
C_TINT = RGBColor(0xEE, 0xF4, 0xFB)  # subtle card / header tint
C_BAR = RGBColor(0x33, 0x33, 0x33)  # dark footer bar under every content slide
C_ORANGE = RGBColor(0xD8, 0x6A, 0x1C)  # short English section tag over the title

HEX_TITLE = "236BB6"
HEX_TEXT = "000000"
HEX_MUTED = "595959"
HEX_LINE = "D0D7DE"
HEX_TINT = "EEF4FB"
HEX_WHITE = "FFFFFF"
HEX_BAR = "333333"
HEX_ORANGE = "D86A1C"


@dataclass(frozen=True)
class Geometry:
    """Slide geometry and type scale for one aspect ratio (inches / points)."""

    key: str
    width: float
    height: float
    margin_x: float
    title_top: float
    title_h: float
    title_size: int
    title_min: int
    rule_gap: float
    body_top: float
    body_bottom: float
    body_size: int
    body_min: int
    sub_size: int
    table_size: int
    table_min: int
    page_size: int
    footer_size: int
    gutter: float

    @property
    def content_w(self) -> float:
        return self.width - 2 * self.margin_x

    @property
    def content_right(self) -> float:
        return self.width - self.margin_x

    @property
    def body_h(self) -> float:
        return self.body_bottom - self.body_top

    @property
    def rule_y(self) -> float:
        return self.title_top + self.title_h + self.rule_gap


WIDE = Geometry(
    key="16:9",
    width=13.333,
    height=7.5,
    margin_x=0.85,
    title_top=0.52,
    title_h=0.95,
    title_size=28,
    title_min=21,
    rule_gap=0.06,
    body_top=1.86,
    body_bottom=6.60,
    body_size=20,
    body_min=14,
    sub_size=17,
    table_size=17,
    table_min=11,
    page_size=11,
    footer_size=10,
    gutter=0.5,
)

STANDARD = Geometry(
    key="4:3",
    width=10.0,
    height=7.5,
    margin_x=0.62,
    title_top=0.42,
    title_h=0.88,
    title_size=26,
    title_min=19,
    rule_gap=0.05,
    body_top=1.62,
    body_bottom=6.44,
    body_size=19,
    body_min=13,
    sub_size=16,
    table_size=14,
    table_min=10,
    page_size=10,
    footer_size=10,
    gutter=0.4,
)

_ASPECT_ALIASES = {
    "16:9": WIDE,
    "16x9": WIDE,
    "wide": WIDE,
    "widescreen": WIDE,
    "4:3": STANDARD,
    "4x3": STANDARD,
    "standard": STANDARD,
    "classic": STANDARD,
}


def get_geometry(aspect: str | None) -> Geometry:
    """Resolve an aspect-ratio name to its geometry."""
    if not aspect:
        return WIDE
    geo = _ASPECT_ALIASES.get(str(aspect).strip().lower())
    if geo is None:
        raise ValueError(
            f"Unsupported aspect ratio {aspect!r}. Use one of: "
            + ", ".join(sorted({g.key for g in _ASPECT_ALIASES.values()}))
        )
    return geo


def scaled(geo: Geometry, factor: float) -> Geometry:
    """Copy of a geometry with every type size scaled by ``factor``."""
    return replace(
        geo,
        title_size=max(geo.title_min, round(geo.title_size * factor)),
        body_size=max(geo.body_min, round(geo.body_size * factor)),
        sub_size=max(geo.body_min, round(geo.sub_size * factor)),
        table_size=max(geo.table_min, round(geo.table_size * factor)),
        page_size=max(10, round(geo.page_size * factor)),
        footer_size=max(10, round(geo.footer_size * factor)),
    )


# --- Cover defaults (all overridable from meta.school / the title slide) -------

# Neutral UIT defaults only: the skill carries no other institution's branding.
DEFAULT_SCHOOL_LINE_1 = "ĐẠI HỌC CÔNG NGHỆ THÔNG TIN"
DEFAULT_SCHOOL_LINE_2 = "TRƯỜNG ĐẠI HỌC CÔNG NGHỆ THÔNG TIN – ĐHQG TP.HCM"
DEFAULT_THANKS_TITLE = "Xin cảm ơn Quý Thầy Cô và các bạn đã lắng nghe"

# --- Cover layout (the background photo is configured in the spec) -------------

COVER_PANEL_ALPHA = 78  # % opacity of the white panel behind the cover text
COVER_SCHOOL1_SIZE = 22  # bold school name, 20 on 4:3
COVER_SCHOOL2_SIZE = 16  # long school line, 15 on 4:3
COVER_TITLE_SIZE = 30  # report title (fits down to 22), 26 on 4:3
COVER_SUB_SIZE = 16  # optional subtitle, 15 on 4:3
COVER_COURSE_SIZE = 16  # course name, 14 on 4:3
COVER_META_SIZE = 13  # date / place line, 12 on 4:3

# --- Content-slide chrome -------------------------------------------------------

HEADER_TAG_SIZE = 17  # short English section tag above the title, bold orange
LOGO_H = 0.58  # UIT logo height in the top-right corner (inches)
BAR_HEIGHT = 0.42  # dark footer bar at the bottom of every content slide
BAR_TEXT_SIZE = 12  # course text inside the bar, 10 minimum