"""The style contract is frozen; these tests fail if anyone relaxes it."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from uitslides import theme  # noqa: E402


class TokenTest(unittest.TestCase):
    def test_font_is_arial(self):
        self.assertEqual(theme.FONT_NAME, "Arial")

    def test_title_colour_is_the_uit_blue(self):
        self.assertEqual(theme.HEX_TITLE, "236BB6")
        self.assertEqual(str(theme.C_TITLE), "236BB6")

    def test_body_text_is_black(self):
        self.assertEqual(theme.HEX_TEXT, "000000")
        self.assertEqual(str(theme.C_TEXT), "000000")

    def test_background_is_white(self):
        self.assertEqual(theme.HEX_WHITE, "FFFFFF")

    def test_palette_is_small(self):
        # blue + black text, grey line art, and the dark bar / orange tag chrome
        palette = {theme.HEX_TITLE, theme.HEX_TEXT, theme.HEX_MUTED,
                   theme.HEX_LINE, theme.HEX_TINT, theme.HEX_WHITE,
                   theme.HEX_BAR, theme.HEX_ORANGE}
        self.assertEqual(len(palette), 8)


class AspectTest(unittest.TestCase):
    def test_wide_aliases(self):
        for name in ("16:9", "16x9", "wide", "Widescreen", " 16:9 "):
            self.assertIs(theme.get_geometry(name), theme.WIDE, name)

    def test_standard_aliases(self):
        for name in ("4:3", "4x3", "standard", "Classic"):
            self.assertIs(theme.get_geometry(name), theme.STANDARD, name)

    def test_default_is_wide(self):
        self.assertIs(theme.get_geometry(None), theme.WIDE)
        self.assertIs(theme.get_geometry(""), theme.WIDE)

    def test_unknown_aspect_fails_loudly(self):
        with self.assertRaises(ValueError) as ctx:
            theme.get_geometry("21:9")
        self.assertIn("16:9", str(ctx.exception))

    def test_preset_dimensions(self):
        self.assertAlmostEqual(theme.WIDE.width, 13.333, places=3)
        self.assertAlmostEqual(theme.STANDARD.width, 10.0)
        for geo in (theme.WIDE, theme.STANDARD):
            self.assertAlmostEqual(geo.height, 7.5)


class GeometryTest(unittest.TestCase):
    def test_derived_properties(self):
        for geo in (theme.WIDE, theme.STANDARD):
            self.assertAlmostEqual(geo.content_w, geo.width - 2 * geo.margin_x)
            self.assertAlmostEqual(geo.content_right, geo.width - geo.margin_x)
            self.assertAlmostEqual(geo.body_h, geo.body_bottom - geo.body_top)
            self.assertGreater(geo.body_h, 4.0)

    def test_vertical_order(self):
        for geo in (theme.WIDE, theme.STANDARD):
            self.assertLess(geo.title_top, geo.rule_y)
            self.assertLess(geo.rule_y, geo.body_top)
            self.assertLess(geo.body_top, geo.body_bottom)
            self.assertLess(geo.body_bottom, geo.height)

    def test_type_floors_below_ceilings(self):
        for geo in (theme.WIDE, theme.STANDARD):
            self.assertLess(geo.title_min, geo.title_size)
            self.assertLessEqual(geo.body_min, geo.body_size)
            self.assertLess(geo.table_min, geo.table_size)
            self.assertLess(geo.body_min, geo.title_min)

    def test_no_token_is_smaller_than_the_audit_minimum(self):
        # the auditor warns below 10pt, so no preset may ship a smaller size
        for geo in (theme.WIDE, theme.STANDARD):
            for name in ("title_min", "body_min", "table_min", "page_size", "footer_size"):
                self.assertGreaterEqual(getattr(geo, name), 10, f"{geo.key}.{name}")


class ScaleTest(unittest.TestCase):
    def test_scaled_type_never_goes_below_the_floor(self):
        tiny = theme.scaled(theme.WIDE, 0.1)
        self.assertEqual(tiny.title_size, theme.WIDE.title_min)
        self.assertEqual(tiny.body_size, theme.WIDE.body_min)
        self.assertGreaterEqual(tiny.page_size, 10)
        self.assertGreaterEqual(tiny.footer_size, 10)

    def test_scaled_keeps_geometry(self):
        big = theme.scaled(theme.WIDE, 1.2)
        self.assertEqual(big.margin_x, theme.WIDE.margin_x)
        self.assertEqual(big.body_top, theme.WIDE.body_top)
        self.assertGreater(big.body_size, theme.WIDE.body_size)

    def test_scaled_is_a_copy(self):
        theme.scaled(theme.WIDE, 1.2)
        self.assertEqual(theme.WIDE.body_size, 20)


class CoverDefaultTest(unittest.TestCase):
    def test_school_lines(self):
        # defaults are UIT's, but every one of these is overridable from the spec
        self.assertEqual(theme.DEFAULT_SCHOOL_LINE_1,
                         "ĐẠI HỌC CÔNG NGHỆ THÔNG TIN")
        self.assertEqual(theme.DEFAULT_SCHOOL_LINE_2,
                         "TRƯỜNG ĐẠI HỌC CÔNG NGHỆ THÔNG TIN – ĐHQG TP.HCM")

    def test_bundled_logo_exists(self):
        self.assertTrue((ROOT / "assets" / "logos" / "uit-logo.png").is_file())

    def test_bundled_cover_background_exists(self):
        self.assertTrue((ROOT / "assets" / "background" / "uit.webp").is_file())

    def test_only_the_uit_logo_ships(self):
        # one logo on the cover: no parent-university mark, no faculty lockup
        names = {p.name for p in (ROOT / "assets" / "logos").iterdir() if p.is_file()}
        self.assertEqual(names, {"uit-logo.png"})


if __name__ == "__main__":
    unittest.main()