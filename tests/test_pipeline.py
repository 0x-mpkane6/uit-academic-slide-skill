"""End-to-end: build a deck, audit it, then prove the auditor catches drift.

The negative tests are the point of this file. A style checker that never fails
is decoration; each of these mutates a correct deck behind the builder's back and
asserts the auditor notices.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from pptx import Presentation  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.shapes import MSO_SHAPE_TYPE  # noqa: E402
from pptx.oxml.ns import qn  # noqa: E402
from pptx.util import Inches  # noqa: E402

from uitslides import builder  # noqa: E402
from uitslides import spec as deck_spec  # noqa: E402
from uitslides.audit import audit  # noqa: E402

EXAMPLE = ROOT / "examples" / "example_deck.json"
EMU_IN = 914400


def _codes(report, level: str | None = None) -> set[str]:
    findings = report.errors if level == "error" else report.findings
    return {f.code for f in findings}


class ExampleDeckTest(unittest.TestCase):
    """The shipped example is the reference deck; it must stay clean."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls._tmp.name) / "example.pptx"
        cls.spec = deck_spec.load(EXAMPLE)
        cls.result = builder.build(cls.spec, cls.out)
        cls.report = audit(cls.out)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_spec_has_no_issues(self):
        self.assertEqual(self.spec.issues, [])

    def test_slide_count_matches_spec(self):
        self.assertEqual(self.result.slide_count, len(self.spec.slides))
        self.assertEqual(self.report.slide_count, len(self.spec.slides))

    def test_build_emits_no_warnings(self):
        self.assertEqual(self.result.warnings, [])

    def test_audit_is_clean(self):
        self.assertEqual(self.report.errors, [])
        self.assertEqual(self.report.warnings, [])
        self.assertTrue(self.report.to_dict()["ok"])

    def test_page_numbers_start_after_the_cover(self):
        prs = Presentation(str(self.out))
        slides = list(prs.slides)
        self.assertNotIn('type="slidenum"', slides[0]._element.xml)
        for slide in slides[1:]:
            self.assertIn('type="slidenum"', slide._element.xml)

    def test_titles_are_blue_and_bold(self):
        prs = Presentation(str(self.out))
        seen = 0
        for slide in prs.slides:
            for shape in slide.shapes:
                if shape.name != "UIT.Title":
                    continue
                for paragraph in shape.text_frame.paragraphs:
                    for run in paragraph.runs:
                        if run.text.strip():
                            seen += 1
                            self.assertTrue(run.font.bold, run.text)
                            self.assertEqual(str(run.font.color.rgb), "236BB6")
                            self.assertEqual(run.font.name, "Arial")
        self.assertGreater(seen, 0)

    def test_background_is_white(self):
        prs = Presentation(str(self.out))
        for slide in prs.slides:
            bg = slide._element.find(".//" + qn("p:bg"))
            self.assertIsNotNone(bg, "slide has no explicit background")
            colours = bg.findall(".//" + qn("a:srgbClr"))
            self.assertEqual(len(colours), 1)
            self.assertEqual(colours[0].get("val").upper(), "FFFFFF")

    def test_aspect_ratio(self):
        prs = Presentation(str(self.out))
        self.assertAlmostEqual(prs.slide_width / EMU_IN, 13.333, places=2)
        self.assertAlmostEqual(prs.slide_height / EMU_IN, 7.5, places=2)

    def test_speaker_notes_are_written(self):
        prs = Presentation(str(self.out))
        with_notes = [s for s in prs.slides
                      if s.has_notes_slide and s.notes_slide.notes_text_frame.text.strip()]
        self.assertGreater(len(with_notes), 0)

    def test_cover_picture_is_the_full_bleed_background(self):
        prs = Presentation(str(self.out))
        pictures = [s for s in list(prs.slides)[0].shapes
                    if s.shape_type == MSO_SHAPE_TYPE.PICTURE]
        self.assertEqual(len(pictures), 1, "the cover is one full-bleed photo")
        # the background photo is crop-filled to the exact slide size
        self.assertAlmostEqual(pictures[0].width / EMU_IN, 13.333, places=2)
        self.assertAlmostEqual(pictures[0].height / EMU_IN, 7.5, places=2)

    def test_content_slides_carry_the_uit_logo(self):
        prs = Presentation(str(self.out))
        expected = hashlib.sha1(
            (ROOT / "assets" / "logos" / "uit-logo.png").read_bytes()
        ).hexdigest()
        for slide in list(prs.slides)[1:]:
            logos = [s for s in slide.shapes
                     if s.shape_type == MSO_SHAPE_TYPE.PICTURE and s.image.sha1 == expected]
            self.assertEqual(len(logos), 1, "one logo per content slide")
            # top-right corner, small
            self.assertLess(logos[0].height / EMU_IN, 1.0)
            self.assertAlmostEqual(
                logos[0].left / EMU_IN + logos[0].width / EMU_IN,
                prs.slide_width / EMU_IN - 0.85,
                places=2,
            )

    def test_cover_text_comes_from_the_spec(self):
        prs = Presentation(str(self.out))
        cover = "\n".join(s.text_frame.text for s in list(prs.slides)[0].shapes if s.has_text_frame)
        # the builder wraps long lines; unwrap so exact strings can be matched
        flat = cover.replace("\n", " ")
        slide = self.spec.slides[0]
        self.assertIn(slide["title"], flat)
        self.assertIn(self.spec.meta["school"]["line1"], flat)
        self.assertIn(self.spec.meta["school"]["line2"], flat)
        self.assertIn(self.spec.meta["course"], flat)
        # minimal cover: no subtitle, no group, instructor or author block
        self.assertNotIn("Think Fast", cover)
        self.assertNotIn("Nhóm", cover)
        self.assertNotIn("Giảng viên", cover)
        self.assertNotIn("24520616", cover)

    def test_content_chrome_header_bar_and_page_number(self):
        prs = Presentation(str(self.out))
        slide = list(prs.slides)[1]
        names = [s.name for s in slide.shapes]
        self.assertIn("UIT.Bar", names)
        bar = next(s for s in slide.shapes if s.name == "UIT.Bar")
        self.assertEqual(str(bar.fill.fore_color.rgb), "333333")
        # the header tag is the short English name, bold orange
        header = next(s for s in slide.shapes if s.name == "UIT.Header")
        run = header.text_frame.paragraphs[0].runs[0]
        self.assertEqual(run.text, self.spec.slides[1]["header"])
        self.assertTrue(run.font.bold)
        self.assertEqual(str(run.font.color.rgb), "D86A1C")
        # the bar carries the course (mã môn – tên môn) and a white page number
        bar_text = next(s for s in slide.shapes if s.name == "UIT.BarText")
        self.assertIn(self.spec.meta["course"], bar_text.text_frame.text)
        page = next(s for s in slide.shapes if s.name == "UIT.PageNumber")
        for run in page.text_frame.paragraphs[0].runs:
            if run.text.strip():
                self.assertEqual(str(run.font.color.rgb), "FFFFFF")

    def test_course_can_be_declared_once_in_meta(self):
        # the example sets `meta.course` and leaves it off the title slide
        self.assertNotIn("course", self.spec.slides[0])
        prs = Presentation(str(self.out))
        cover = "\n".join(s.text_frame.text for s in list(prs.slides)[0].shapes if s.has_text_frame)
        self.assertIn(self.spec.meta["course"], cover)

    def test_no_lab_or_faculty_branding(self):
        # the cover lockup is UIT's official two-line one (ĐẠI HỌC QUỐC GIA
        # TP.HCM / TRƯỜNG ĐẠI HỌC CÔNG NGHỆ THÔNG TIN); what must never appear
        # is lab, faculty or third-party template branding
        prs = Presentation(str(self.out))
        text = "\n".join(
            shape.text_frame.text
            for slide in prs.slides for shape in slide.shapes if shape.has_text_frame
        ).lower()
        self.assertNotIn("vnu", text)
        self.assertNotIn("insec", text)
        self.assertNotIn("bộ môn", text)
        self.assertNotIn("khoa mạng", text)


class DriftIsCaughtTest(unittest.TestCase):
    """Mutate a good deck, rebuild the package, expect a specific finding."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.spec = deck_spec.load(EXAMPLE)
        self.path = self.dir / "deck.pptx"
        builder.build(self.spec, self.path)

    def tearDown(self):
        self._tmp.cleanup()

    def _mutate(self, callback):
        prs = Presentation(str(self.path))
        callback(prs)
        prs.save(str(self.path))
        return audit(self.path)

    def test_non_arial_font_is_an_error(self):
        def mutate(prs):
            for slide in prs.slides:
                for shape in slide.shapes:
                    if shape.has_text_frame:
                        for paragraph in shape.text_frame.paragraphs:
                            for run in paragraph.runs:
                                if run.text.strip():
                                    run.font.name = "Calibri"
                                    return

        report = self._mutate(mutate)
        self.assertIn("font", _codes(report, "error"))
        self.assertFalse(report.to_dict()["ok"])

    def test_black_title_is_an_error(self):
        def mutate(prs):
            for slide in prs.slides:
                for shape in slide.shapes:
                    if shape.name == "UIT.Title":
                        shape.text_frame.paragraphs[0].runs[0].font.color.rgb = RGBColor(0, 0, 0)
                        return

        report = self._mutate(mutate)
        self.assertIn("title-color", _codes(report, "error"))

    def test_unbold_title_is_an_error(self):
        def mutate(prs):
            for slide in prs.slides:
                for shape in slide.shapes:
                    if shape.name == "UIT.Title":
                        shape.text_frame.paragraphs[0].runs[0].font.bold = False
                        return

        report = self._mutate(mutate)
        self.assertIn("title-bold", _codes(report, "error"))

    def test_missing_page_number_is_an_error(self):
        def mutate(prs):
            slide = list(prs.slides)[1]
            for field in slide._element.findall(".//" + qn("a:fld")):
                if field.get("type") == "slidenum":
                    field.getparent().remove(field)

        report = self._mutate(mutate)
        self.assertIn("page-number", _codes(report, "error"))

    def test_colour_outside_the_palette_warns(self):
        def mutate(prs):
            for slide in prs.slides:
                for shape in slide.shapes:
                    if shape.name == "UIT.Text" and shape.text_frame.text.strip():
                        shape.text_frame.paragraphs[0].runs[0].font.color.rgb = RGBColor(
                            0xFF, 0x00, 0x00
                        )
                        return

        report = self._mutate(mutate)
        self.assertIn("color", _codes(report, "warning"))

    def test_off_slide_shape_is_an_error(self):
        def mutate(prs):
            shape = list(prs.slides)[1].shapes[0]
            shape.left = Inches(20)

        report = self._mutate(mutate)
        self.assertIn("bounds", _codes(report, "error"))

    def test_crushed_text_box_overflows(self):
        def mutate(prs):
            for slide in list(prs.slides)[1:]:
                for shape in slide.shapes:
                    if shape.name == "UIT.Text" and shape.text_frame.text.strip():
                        shape.height = Inches(0.2)
                        return

        report = self._mutate(mutate)
        self.assertIn("overflow", _codes(report, "error"))

    def test_coloured_background_is_an_error(self):
        def mutate(prs):
            slide = list(prs.slides)[2]
            fill = slide.background.fill
            fill.solid()
            fill.fore_color.rgb = RGBColor(0xEE, 0xF4, 0xFB)

        report = self._mutate(mutate)
        self.assertIn("background", _codes(report, "error"))


class GenericCoverTest(unittest.TestCase):
    """Only ``title`` is mandatory: every identity field is optional user data."""

    def test_bare_cover_builds_and_audits_clean(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            (directory / "deck.json").write_text(json.dumps({
                "slides": [
                    {"type": "title", "title": "Một đồ án bất kỳ"},
                    {"type": "thanks", "title": "Cảm ơn"},
                ],
            }, ensure_ascii=False), encoding="utf-8")
            spec = deck_spec.load(directory / "deck.json")
            self.assertEqual(spec.issues, [])
            out = directory / "deck.pptx"
            builder.build(spec, out)
            self.assertEqual([f.message for f in audit(out).findings], [])

            prs = Presentation(str(out))
            cover = "\n".join(
                s.text_frame.text for s in list(prs.slides)[0].shapes if s.has_text_frame
            )
            self.assertIn("Một đồ án bất kỳ", cover)
            # no course/instructor/author data -> no empty labels are drawn
            self.assertNotIn("Môn học", cover)
            self.assertNotIn("Giảng viên hướng dẫn", cover)
            self.assertNotIn("Thực hiện", cover)


class AspectSwitchTest(unittest.TestCase):
    """4:3 is a config flag, not a fork of the code."""

    def test_standard_deck_builds_and_audits_clean(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            shutil.copytree(EXAMPLE.parent, directory, dirs_exist_ok=True)
            spec_path = directory / "example_deck.json"
            payload = json.loads(spec_path.read_text(encoding="utf-8"))
            payload["meta"]["aspect"] = "4:3"
            spec_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            spec = deck_spec.load(spec_path)
            self.assertEqual(spec.issues, [])
            self.assertEqual(spec.geometry.key, "4:3")
            out = directory / "deck.pptx"
            builder.build(spec, out)

            prs = Presentation(str(out))
            self.assertAlmostEqual(prs.slide_width / EMU_IN, 10.0, places=2)
            report = audit(out)
            self.assertEqual([f.message for f in report.findings], [])


class PageNumbersOffTest(unittest.TestCase):
    def test_none_mode_builds_without_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            payload = deck_spec.dump_example()
            payload["meta"]["page_numbers"] = "none"
            (directory / "deck.json").write_text(
                json.dumps(payload, ensure_ascii=False), encoding="utf-8"
            )
            spec = deck_spec.load(directory / "deck.json")
            out = directory / "deck.pptx"
            builder.build(spec, out)
            prs = Presentation(str(out))
            for slide in prs.slides:
                self.assertNotIn('type="slidenum"', slide._element.xml)


if __name__ == "__main__":
    unittest.main()