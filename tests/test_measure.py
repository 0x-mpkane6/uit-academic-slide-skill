"""Text measurement: the auto-fit guarantee depends on these being right."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from uitslides.measure import (  # noqa: E402
    Block,
    block_height_in,
    fit_scale,
    line_height_in,
    shrink_sizes,
    text_width_in,
    wrap_runs,
    wrap_text,
)

VI = ("Mô hình phát hiện hiện nay chỉ trả về nhãn nhưng thiếu ngữ cảnh để "
      "đưa ra quyết định phản ứng phù hợp với từng loại tấn công.")


class WidthTest(unittest.TestCase):
    def test_empty_string_is_zero(self):
        self.assertEqual(text_width_in("", 20), 0.0)

    def test_width_grows_with_size(self):
        self.assertLess(text_width_in(VI, 14), text_width_in(VI, 20))

    def test_bold_is_wider_than_regular(self):
        self.assertGreater(text_width_in("Bao cao do an", 20, bold=True),
                           text_width_in("Bao cao do an", 20))

    def test_vietnamese_text_measures_and_wraps_cleanly(self):
        width = text_width_in(VI, 20)
        self.assertGreater(width, 1.0)
        lines = wrap_text(VI, 4.0, 20)
        self.assertEqual("".join(lines).replace(" ", ""), VI.replace(" ", ""))

    def test_line_height(self):
        self.assertAlmostEqual(line_height_in(20), 20 * 1.22 / 72)
        self.assertAlmostEqual(line_height_in(20, 1.5), line_height_in(20) * 1.5)
        self.assertGreater(line_height_in(20), line_height_in(14))


class WrapTest(unittest.TestCase):
    def test_every_line_fits_the_column(self):
        for width in (2.0, 5.0, 8.0):
            for line in wrap_text(VI, width, 20):
                self.assertLessEqual(text_width_in(line, 20), width + 1e-6, line)

    def test_words_are_preserved(self):
        self.assertEqual(" ".join(wrap_text(VI, 4.0, 20)).split(), VI.split())

    def test_narrower_column_gives_more_lines(self):
        self.assertGreater(len(wrap_text(VI, 3.0, 20)), len(wrap_text(VI, 9.0, 20)))

    def test_long_token_is_hard_broken(self):
        token = "iotid20_2024_full_features_normalized_combined_v3_final.parquet"
        lines = wrap_text(token, 1.2, 20)
        self.assertGreater(len(lines), 1)
        for line in lines:
            self.assertLessEqual(text_width_in(line, 20), 1.2 + 1e-6)

    def test_zero_width_does_not_hang(self):
        self.assertEqual(wrap_text("abc", 0, 20), ["abc"])

    def test_blank_text(self):
        self.assertEqual(wrap_text("   ", 5, 20), [""])


class WrapRunsTest(unittest.TestCase):
    def test_bold_lead_is_measured_as_bold(self):
        plain = wrap_runs([("Nhãn phát hiện và ngữ cảnh", False)], 3.0, 20)
        bold = wrap_runs([("Nhãn phát hiện", True), (" và ngữ cảnh", False)], 3.0, 20)
        self.assertGreaterEqual(len(bold), 1)
        for line in bold:
            self.assertLessEqual(text_width_in(line, 20, bold=True), 3.0 + 1e-6)
        self.assertLessEqual(len(plain), len(bold) + 1)

    def test_segments_are_joined_without_dropping_words(self):
        segments = [("Độ trễ:", True), (" ", False), ("0,9 s đầu-cuối", False)]
        lines = wrap_runs(segments, 8.0, 20)
        self.assertEqual(" ".join(lines), "Độ trễ: 0,9 s đầu-cuối")

    def test_empty_segments(self):
        self.assertEqual(wrap_runs([], 5.0, 20), [""])
        self.assertEqual(wrap_runs([("", True), ("", False)], 5.0, 20), [""])


class BlockTest(unittest.TestCase):
    def test_lead_segments(self):
        block = Block(text="0,9 s", size=20, lead="Độ trễ:")
        self.assertEqual(block.segments(),
                         [("Độ trễ:", True), (" ", False), ("0,9 s", False)])

    def test_plain_segments_keep_bold(self):
        block = Block(text="Nhãn", size=20, bold=True)
        self.assertEqual(block.segments(), [("Nhãn", True)])

    def test_indent_reduces_usable_width(self):
        long = "một dòng rất dài cần đo chính xác chiều rộng khả dụng của hộp văn bản"
        flat_h, flat_lines = Block(text=long, size=20).measure(4.0)
        ind_h, ind_lines = Block(text=long, size=20, indent=1.0).measure(4.0)
        self.assertGreaterEqual(len(ind_lines), len(flat_lines))
        self.assertGreaterEqual(ind_h, flat_h)

    def test_spacing_multiplies_height(self):
        tight, _ = Block(text="một dòng", size=20, spacing=1.0).measure(6.0)
        loose, _ = Block(text="một dòng", size=20, spacing=1.5).measure(6.0)
        self.assertAlmostEqual(loose, tight * 1.5, places=6)

    def test_block_height_accumulates_spacing(self):
        blocks = [
            Block(text="một", size=20, space_after=12),
            Block(text="hai", size=20, space_after=0),
        ]
        total, wrapped = block_height_in(blocks, 6.0)
        self.assertEqual(len(wrapped), 2)
        self.assertAlmostEqual(total, line_height_in(20) * 2 + 12 / 72, places=6)


class FitTest(unittest.TestCase):
    def _make(self, text):
        return lambda size: [Block(text=text, size=size, space_after=6)]

    def test_picks_the_largest_size_that_fits(self):
        sizes = shrink_sizes(20, 14)
        self.assertEqual(sizes[0], 20)
        self.assertEqual(sizes[-1], 14)
        size, blocks, wrapped, fits = fit_scale(self._make(VI), 4.0, 6.0, sizes)
        self.assertTrue(fits)
        self.assertEqual(size, 20)

    def test_shrinks_when_the_box_is_small(self):
        size, _, _, fits = fit_scale(self._make(VI), 4.0, 0.9, shrink_sizes(20, 14))
        self.assertTrue(fits)
        self.assertLess(size, 20)

    def test_reports_when_even_the_floor_overflows(self):
        _, _, _, fits = fit_scale(self._make(VI * 4), 3.0, 0.4, shrink_sizes(20, 14))
        self.assertFalse(fits)

    def test_degenerate_size_range(self):
        self.assertEqual(shrink_sizes(14, 14), [14])
        self.assertEqual(shrink_sizes(10, 14), [10])


if __name__ == "__main__":
    unittest.main()