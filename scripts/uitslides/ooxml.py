"""Low-level DrawingML helpers that python-pptx does not expose."""

from __future__ import annotations

import uuid

from pptx.oxml.ns import qn
from pptx.util import Emu, Pt
from lxml import etree

A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"

_BULLET_SUCCESSORS = ("a:tabLst", "a:defRPr", "a:extLst")

_CELL_BORDER_SUCCESSORS = (
    "a:cell3D",
    "a:headers",
    "a:solidFill",
    "a:noFill",
    "a:gradFill",
    "a:blipFill",
    "a:pattFill",
    "a:grpFill",
    "a:extLst",
)


def _el(tag: str, **attrs) -> etree._Element:
    el = etree.SubElement(etree.Element("dummy"), qn(tag))
    for key, value in attrs.items():
        el.set(key, str(value))
    return el


def set_bullet(paragraph, char: str = "•", indent_in: float = 0.24, font: str = "Arial",
               size_pct: int | None = None) -> None:
    """Give a paragraph a real PowerPoint bullet glyph and hanging indent."""
    p_pr = paragraph._p.get_or_add_pPr()
    p_pr.set("marL", str(int(Emu(Pt(0)) + indent_in * 914400)))
    p_pr.set("indent", str(int(-indent_in * 914400)))

    for tag in ("a:buNone", "a:buChar", "a:buAutoNum", "a:buFont", "a:buSzPct", "a:buClr"):
        for existing in p_pr.findall(qn(tag)):
            p_pr.remove(existing)

    if size_pct:
        size = _el("a:buSzPct", val=str(int(size_pct * 1000)))
        p_pr.insert_element_before(size, *_BULLET_SUCCESSORS)
    bu_font = _el("a:buFont", typeface=font)
    p_pr.insert_element_before(bu_font, *_BULLET_SUCCESSORS)
    bu_char = _el("a:buChar", char=char)
    p_pr.insert_element_before(bu_char, *_BULLET_SUCCESSORS)


def clear_bullet(paragraph) -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    p_pr.set("marL", "0")
    p_pr.set("indent", "0")
    for existing in p_pr.findall(qn("a:buChar")) + p_pr.findall(qn("a:buAutoNum")):
        p_pr.remove(existing)
    if p_pr.find(qn("a:buNone")) is None:
        p_pr.insert_element_before(_el("a:buNone"), *_BULLET_SUCCESSORS)


def set_slide_number_field(text_frame, current: int, total: int | None = None,
                           size_pt: float = 11, color: str = "595959",
                           fmt: str = "n") -> None:
    """Write a live ``slidenum`` field into the first paragraph of a text frame.

    PowerPoint keeps the number correct if slides are reordered later; the
    literal text is only a fallback for viewers that ignore fields.
    """
    paragraph = text_frame.paragraphs[0]
    p = paragraph._p
    for child in list(p):
        if child.tag == qn("a:fld"):
            p.remove(child)

    label = str(current) if fmt == "n" else f"{current}"
    field = etree.SubElement(
        etree.Element("dummy"),
        qn("a:fld"),
        id="{" + str(uuid.uuid4()).upper() + "}",
        type="slidenum",
    )
    r_pr = etree.SubElement(field, qn("a:rPr"), lang="vi-VN", sz=str(int(size_pt * 100)))
    solid = etree.SubElement(r_pr, qn("a:solidFill"))
    etree.SubElement(solid, qn("a:srgbClr"), val=color)
    etree.SubElement(r_pr, qn("a:latin"), typeface="Arial")
    etree.SubElement(r_pr, qn("a:cs"), typeface="Arial")
    t = etree.SubElement(field, qn("a:t"))
    t.text = label
    p.append(field)

    if fmt == "n/total" and total:
        run = paragraph.add_run()
        run.text = f" / {total}"
        run.font.name = "Arial"
        run.font.size = Pt(size_pt)
        from pptx.dml.color import RGBColor

        run.font.color.rgb = RGBColor.from_string(color)


def set_cell_border(cell, edges: str = "LRTB", color: str = "D0D7DE",
                    width_pt: float = 0.75) -> None:
    """Explicit cell borders (python-pptx has no API for them)."""
    tc_pr = cell._tc.get_or_add_tcPr()
    for edge in edges:
        tag = f"a:ln{edge}"
        for existing in tc_pr.findall(qn(tag)):
            tc_pr.remove(existing)
        ln = etree.SubElement(
            etree.Element("dummy"),
            qn(tag),
            w=str(int(width_pt * 12700)),
            cap="flat",
            cmpd="sng",
            algn="ctr",
        )
        solid = etree.SubElement(ln, qn("a:solidFill"))
        etree.SubElement(solid, qn("a:srgbClr"), val=color)
        etree.SubElement(ln, qn("a:prstDash"), val="solid")
        tc_pr.insert_element_before(ln, *_CELL_BORDER_SUCCESSORS)


def set_shape_no_shadow(shape) -> None:
    """Remove the theme shadow that some viewers apply to autoshapes."""
    sp_pr = shape._element.spPr
    if sp_pr.find(qn("a:effectLst")) is None:
        etree.SubElement(sp_pr, qn("a:effectLst"))


def set_character_spacing(run, spacing_pt: float) -> None:
    """Letter spacing in 1/100 pt (used on the cover kicker)."""
    r_pr = run._r.get_or_add_rPr()
    r_pr.set("spc", str(int(spacing_pt * 100)))


def set_run_fonts(run, name: str) -> None:
    """Force the Latin *and* complex-script font so no theme font can leak in."""
    r_pr = run._r.get_or_add_rPr()
    latin = r_pr.find(qn("a:latin"))
    if latin is None:
        latin = etree.SubElement(r_pr, qn("a:latin"))
    latin.set("typeface", name)
    cs = r_pr.find(qn("a:cs"))
    if cs is None:
        cs = etree.SubElement(r_pr, qn("a:cs"))
    cs.set("typeface", name)