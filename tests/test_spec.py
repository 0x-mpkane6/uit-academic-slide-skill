"""Deck-spec loading and validation: bad input must fail before anything is drawn."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from uitslides import theme  # noqa: E402
from uitslides import spec as deck_spec  # noqa: E402


def _write(directory: Path, payload: dict, name: str = "deck.json") -> Path:
    path = directory / name
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def _png(directory: Path, name: str = "figure.png") -> Path:
    from PIL import Image

    path = directory / name
    Image.new("RGB", (200, 120), "white").save(path)
    return path


class LoadTest(unittest.TestCase):
    def test_starter_spec_is_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(Path(tmp), deck_spec.dump_example())
            loaded = deck_spec.load(path)
            self.assertEqual(loaded.issues, [])
            self.assertEqual(len(loaded.slides), 2)
            self.assertEqual(loaded.geometry.key, "16:9")

    def test_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            deck_spec.load(Path(tempfile.gettempdir()) / "definitely-not-here.json")

    def test_no_slides_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(Path(tmp), {"meta": {}, "slides": []})
            with self.assertRaises(ValueError):
                deck_spec.load(path)

    def test_empty_slides_key_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write(Path(tmp), {"meta": {}})
            with self.assertRaises(ValueError):
                deck_spec.load(path)


class ValidationTest(unittest.TestCase):
    def _issues(self, payload: dict, directory: Path) -> list[str]:
        return deck_spec.load(_write(directory, payload)).issues

    def test_unknown_type(self):
        with tempfile.TemporaryDirectory() as tmp:
            issues = self._issues(
                {"slides": [{"type": "text", "title": "x"}]}, Path(tmp)
            )
            self.assertTrue(any("unknown type" in i for i in issues), issues)

    def test_missing_required_field(self):
        with tempfile.TemporaryDirectory() as tmp:
            issues = self._issues({"slides": [{"type": "bullets"}]}, Path(tmp))
            self.assertTrue(any("missing required field 'title'" in i for i in issues))

    def test_empty_bullets(self):
        with tempfile.TemporaryDirectory() as tmp:
            issues = self._issues(
                {"slides": [{"type": "bullets", "title": "t", "bullets": []}]}, Path(tmp)
            )
            self.assertTrue(any("no bullets" in i for i in issues), issues)

    def test_two_column_needs_one_side(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = {"slides": [{"type": "two_column", "title": "t", "left": {}, "right": {}}]}
            self.assertTrue(any("no bullets" in i for i in self._issues(empty, Path(tmp))))
            ok = {"slides": [{"type": "two_column", "title": "t",
                              "left": {"bullets": ["một"]}}]}
            self.assertEqual(self._issues(ok, Path(tmp)), [])

    def test_table_row_length_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            issues = self._issues(
                {"slides": [{"type": "table", "columns": ["A", "B"],
                             "rows": [["1"], ["2", "3"]]}]},
                Path(tmp),
            )
            self.assertTrue(any("row 1 has 1 cells" in i for i in issues), issues)

    def test_missing_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            issues = self._issues(
                {"slides": [{"type": "figure", "image": "figures/nope.png"}]}, Path(tmp)
            )
            self.assertTrue(any("image not found" in i for i in issues), issues)

    def test_unsupported_image_extension(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "figures").mkdir()
            (Path(tmp) / "figures" / "data.csv").write_text("a,b", encoding="utf-8")
            issues = self._issues(
                {"slides": [{"type": "figure", "image": "figures/data.csv"}]}, Path(tmp)
            )
            self.assertTrue(any("unsupported image type" in i for i in issues), issues)

    def test_bad_aspect_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            issues = self._issues(
                {"meta": {"aspect": "21:9"},
                 "slides": [{"type": "thanks"}]},
                Path(tmp),
            )
            self.assertTrue(any("aspect" in i.lower() for i in issues), issues)

    def test_bad_page_number_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            issues = self._issues(
                {"meta": {"page_numbers": "odd"}, "slides": [{"type": "thanks"}]},
                Path(tmp),
            )
            self.assertTrue(any("page_numbers" in i for i in issues), issues)

    def test_unknown_keys_are_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            issues = self._issues(
                {"slides": [{"type": "thanks", "whatever": 1, "notes": "ok"}]},
                Path(tmp),
            )
            self.assertEqual(issues, [])


class ResolveTest(unittest.TestCase):
    def test_relative_paths_resolve_against_the_spec_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            image = _png(directory)
            loaded = deck_spec.load(_write(directory, {
                "slides": [{"type": "figure", "image": image.name}],
            }))
            self.assertEqual(loaded.issues, [])
            self.assertEqual(loaded.resolve(image.name), image.resolve())

    def test_absolute_paths_pass_through(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            image = _png(directory).resolve()
            loaded = deck_spec.load(_write(directory, {
                "slides": [{"type": "figure", "image": str(image)}],
            }))
            self.assertEqual(loaded.resolve(str(image)), image)

    def test_missing_logo_falls_back_to_the_bundled_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            loaded = deck_spec.load(_write(Path(tmp), {
                "meta": {"logos": {"uit": "assets/none.png"}},
                "slides": [{"type": "thanks"}],
            }))
            self.assertTrue(any("logo 'uit' not found" in i for i in loaded.issues))
            self.assertEqual(loaded.logo("uit"), deck_spec.DEFAULT_LOGOS["uit"])

    def test_bundled_logo_is_the_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            loaded = deck_spec.load(_write(Path(tmp), {"slides": [{"type": "thanks"}]}))
            logo = loaded.logo("uit")
            self.assertIsNotNone(logo)
            self.assertEqual(Path(logo).name, "uit-logo.png")
            self.assertTrue(Path(logo).is_file())

    def test_bundled_background_is_the_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            loaded = deck_spec.load(_write(Path(tmp), {"slides": [{"type": "thanks"}]}))
            background = loaded.background()
            self.assertIsNotNone(background)
            self.assertEqual(Path(background).name, "uit.webp")
            self.assertTrue(Path(background).is_file())

    def test_missing_background_falls_back_to_the_bundled_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            loaded = deck_spec.load(_write(Path(tmp), {
                "meta": {"background": "photos/nope.webp"},
                "slides": [{"type": "title", "title": "x"}],
            }))
            self.assertTrue(any("background not found" in i for i in loaded.issues))
            self.assertEqual(loaded.background(), deck_spec.DEFAULT_BACKGROUND)

    def test_custom_background_in_the_spec_dir_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            photo = _png(directory, "campus.png")
            loaded = deck_spec.load(_write(directory, {
                "meta": {"background": "campus.png"},
                "slides": [{"type": "title", "title": "x"}],
            }))
            self.assertEqual(loaded.issues, [])
            self.assertEqual(loaded.background(), photo.resolve())

    def test_no_second_logo_slot_exists(self):
        # the cover is generic UIT: a parent-university logo is not a thing here
        self.assertEqual(list(deck_spec.DEFAULT_LOGOS), ["uit"])
        with tempfile.TemporaryDirectory() as tmp:
            loaded = deck_spec.load(_write(Path(tmp), {"slides": [{"type": "thanks"}]}))
            self.assertIsNone(loaded.logo("vnu"))


class GeometryMetaTest(unittest.TestCase):
    def test_aspect_switch(self):
        with tempfile.TemporaryDirectory() as tmp:
            loaded = deck_spec.load(_write(Path(tmp), {
                "meta": {"aspect": "4:3"},
                "slides": [{"type": "thanks"}],
            }))
            self.assertEqual(loaded.geometry.key, "4:3")
            self.assertAlmostEqual(loaded.geometry.width, 10.0)

    def test_scale_meta(self):
        with tempfile.TemporaryDirectory() as tmp:
            loaded = deck_spec.load(_write(Path(tmp), {
                "meta": {"scale": 1.1},
                "slides": [{"type": "thanks"}],
            }))
            self.assertGreater(loaded.geometry.body_size, theme.WIDE.body_size)

    def test_footer_and_page_numbers_meta(self):
        with tempfile.TemporaryDirectory() as tmp:
            loaded = deck_spec.load(_write(Path(tmp), {
                "meta": {"footer": "Nhóm 5", "page_numbers": "n/total"},
                "slides": [{"type": "thanks"}],
            }))
            self.assertEqual(loaded.footer_text, "Nhóm 5")
            self.assertEqual(loaded.page_number_mode, "n/total")


if __name__ == "__main__":
    unittest.main()