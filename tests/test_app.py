"""Tests for font_mini.app. The test font is built in memory with
fontTools.fontBuilder, so no binary fixtures live in the repo."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

from font_mini.app import dedupe, make_subset, missing_chars, open_font, output_path


def build_test_font(path: Path) -> None:
    """Minimal TrueType font with glyphs for A, B, and 首."""
    fb = FontBuilder(1000, isTTF=True)
    glyph_order = [".notdef", "A", "B", "shou"]
    fb.setupGlyphOrder(glyph_order)
    fb.setupCharacterMap({ord("A"): "A", ord("B"): "B", ord("首"): "shou"})

    pen = TTGlyphPen(None)
    pen.moveTo((0, 0))
    pen.lineTo((0, 700))
    pen.lineTo((500, 700))
    pen.lineTo((500, 0))
    pen.closePath()
    box = pen.glyph()
    fb.setupGlyf({name: box for name in glyph_order})

    fb.setupHorizontalMetrics({name: (600, 0) for name in glyph_order})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": "FontMiniTest", "styleName": "Regular"})
    fb.setupOS2()
    fb.setupPost()
    fb.save(str(path))


class FontMiniTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.font_path = Path(cls.tmp.name) / "TestFont.ttf"
        build_test_font(cls.font_path)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_dedupe_strips_whitespace_and_duplicates(self):
        self.assertEqual(dedupe("A A\nB首首A"), "AB首")

    def test_missing_chars_detected(self):
        font = open_font(self.font_path)
        self.assertEqual(missing_chars(font, "A首页"), "页")

    def test_output_path_strips_subset_suffix(self):
        font = open_font(self.font_path)
        p = output_path(Path("Foo-subset.woff2"), font, "woff2")
        self.assertEqual(p.name, "Foo-mini.woff2")
        p = output_path(Path("Foo.ttf"), font, "ttf")
        self.assertEqual(p.name, "Foo-mini.ttf")  # TrueType outlines -> .ttf

    def test_subset_roundtrip_keeps_requested_skips_missing(self):
        result = make_subset(self.font_path, "A首页", fmt="woff2")
        self.assertEqual(result.kept, "A首")
        self.assertEqual(result.skipped, "页")
        self.assertTrue(result.output.exists())
        self.assertLess(result.output_bytes, result.source_bytes + 1024)
        # source untouched
        self.assertEqual(result.output.name, "TestFont-mini.woff2")
        self.assertTrue(self.font_path.exists())
        # reopen and verify cmap is exactly the kept set
        mini = open_font(result.output)
        cmap = mini.getBestCmap()
        self.assertIn(ord("A"), cmap)
        self.assertIn(ord("首"), cmap)
        self.assertNotIn(ord("B"), cmap)

    def test_all_chars_missing_raises(self):
        with self.assertRaises(ValueError):
            make_subset(self.font_path, "页面", fmt="ttf")

    def test_ttf_export_from_truetype_gets_ttf_extension(self):
        result = make_subset(self.font_path, "AB", fmt="ttf")
        self.assertTrue(result.output.name.endswith("-mini.ttf"))


if __name__ == "__main__":
    unittest.main()
