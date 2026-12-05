"""
Tests for saving the canvas's drawing as a PDF, PNG or SVG file.

Run with: python -m unittest
The tests reading a real canvas need a display, and are skipped without one.
"""

import io
import math
import os
import re
import tempfile
import tkinter as tk
import unittest
import xml.etree.ElementTree as ET
import zlib

from PIL import Image

from .canvas_export import (FRAME_COLOR, PIXELS_PER_INCH, PNG_SIZE, Shape,
                            canvas_shapes, dashes, num, pdf, png, save, svg)

WHITE = (255, 255, 255)
RED = (221, 34, 51)
BLUE = (30, 111, 217)

# A 200 x 100 canvas: a white background, a red square, a blue dashed line
# along y = 80 and a blue dot.
SHAPES = [
    Shape("polygon", [(0, 0), (200, 0), (200, 100), (0, 100)], WHITE, None,
          0, ()),
    Shape("polygon", [(20, 20), (60, 20), (60, 60), (20, 60)], RED, None,
          1, ()),
    Shape("line", [(100, 80), (190, 80)], None, BLUE, 2, (10, 10)),
    Shape("oval", [(140, 20), (160, 40)], BLUE, None, 1, ()),
]


class DashesTest(unittest.TestCase):
    def test_solid_line_is_one_dash(self):
        points = [(0, 0), (10, 0), (10, 10)]
        self.assertEqual(dashes(points, []), [points])

    def test_dashes_continue_round_corners(self):
        pieces = dashes([(0, 0), (10, 0), (10, 10)], [4, 3])
        self.assertEqual(pieces, [[(0, 0), (4, 0)],
                                  [(7, 0), (10, 0), (10, 1)],
                                  [(10, 4), (10, 8)]])

    def test_odd_pattern_alternates(self):
        # [3] is 3 on and 3 off, and [1, 2, 3] is 1 on, 2 off, 3 on, 1 off,
        # 2 on, 3 off.
        self.assertEqual(dashes([(0, 0), (12, 0)], [3]),
                         [[(0, 0), (3, 0)], [(6, 0), (9, 0)]])
        self.assertEqual(dashes([(0, 0), (12, 0)], [1, 2, 3]),
                         [[(0, 0), (1, 0)], [(3, 0), (6, 0)],
                          [(7, 0), (9, 0)]])


def first_group(pattern, data, flags=0):
    """The first group of the pattern's first match in data, which has one."""
    match = re.search(pattern, data, flags)
    assert match is not None
    return match[1]


class PdfTest(unittest.TestCase):
    def setUp(self):
        self.data = pdf(SHAPES, 200, 100)

    def test_cross_reference_table_points_at_objects(self):
        xref = int(first_group(rb"startxref\n(\d+)", self.data))
        self.assertTrue(self.data[xref:].startswith(b"xref\n0 5\n"))
        offsets = re.findall(rb"(\d{10}) 00000 n \n", self.data[xref:])
        self.assertEqual(len(offsets), 4)
        for i, offset in enumerate(offsets, 1):
            self.assertTrue(self.data[int(offset):].startswith(
                f"{i} 0 obj\n".encode()))

    def test_page_is_canvas_size_in_points(self):
        scale = 72 / PIXELS_PER_INCH
        self.assertIn(f"/MediaBox [0 0 {num(200 * scale)} {num(100 * scale)}]"
                      .encode(), self.data)

    def test_content_draws_the_shapes(self):
        stream = first_group(rb"stream\n(.*)\nendstream", self.data, re.S)
        content = zlib.decompress(stream).decode()
        self.assertEqual(content.count("f*"), 3)  # the polygons and the dot
        self.assertIn("[10 10] 0 d", content)  # the dashed line
        self.assertEqual(content.count(" c\n"), 4)  # the dot's four quarters


class SvgTest(unittest.TestCase):
    def test_elements(self):
        root = ET.fromstring(svg(SHAPES, 200, 100))
        self.assertEqual(root.get("viewBox"), "0 0 200 100")
        tags = [e.tag.split("}")[1] for e in root]
        self.assertEqual(tags, ["polygon", "polygon", "polyline", "ellipse"])
        line = root[2]
        self.assertEqual(line.get("fill"), "none")
        self.assertEqual(line.get("stroke"), "#1e6fd9")
        self.assertEqual(line.get("stroke-dasharray"), "10 10")
        self.assertEqual((root[3].get("cx"), root[3].get("rx")), ("150", "10"))


class PngTest(unittest.TestCase):
    def setUp(self):
        self.image = Image.open(io.BytesIO(png(SHAPES, 200, 100)))
        self.scale = PNG_SIZE / 200

    def color(self, x, y):
        return self.image.getpixel((round(x * self.scale),
                                    round(y * self.scale)))

    def test_size_and_resolution(self):
        self.assertEqual(self.image.size, (PNG_SIZE, PNG_SIZE // 2))
        dpi = self.image.info["dpi"][0]
        self.assertAlmostEqual(dpi, PIXELS_PER_INCH * self.scale, places=0)

    def test_colors(self):
        self.assertEqual(self.color(40, 40), RED)
        self.assertEqual(self.color(150, 30), BLUE)
        self.assertEqual(self.color(100, 30), WHITE)
        self.assertEqual(self.color(105, 80), BLUE)  # a dash
        self.assertEqual(self.color(115, 80), WHITE)  # a gap


class CanvasTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as e:
            raise unittest.SkipTest(f"no display: {e}")
        cls.canvas = tk.Canvas(cls.root, width=200, height=100, bg="white",
                               highlightthickness=0)
        cls.canvas.pack()
        cls.canvas.create_polygon([(20, 20), (60, 20), (60, 60)],
                                  fill="#eee", outline="")
        cls.canvas.create_line([(100, 80), (150, 80), (150, 90)],
                               fill="red", width=2, dash=(4, 3))
        cls.canvas.create_oval(160, 40, 140, 20, fill="#1e6fd9", outline="")
        cls.canvas.create_line(0, 0, 50, 50, tags="hover")
        cls.root.update()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def test_shapes(self):
        background, polygon, line, oval, frame = canvas_shapes(
            self.canvas, skip_tags=("hover",))
        self.assertEqual(background.fill, WHITE)
        self.assertEqual(polygon, Shape("polygon", [(20, 20), (60, 20),
                                                    (60, 60)],
                                        (238, 238, 238), None, 1, ()))
        self.assertEqual(line, Shape("line", [(100, 80), (150, 80), (150, 90)],
                                     None, (255, 0, 0), 2, (4, 3)))
        # The oval's corners are sorted.
        self.assertEqual(oval.points, [(140, 20), (160, 40)])
        self.assertEqual(frame.stroke, FRAME_COLOR)

    def test_hover_is_left_out_only_when_asked(self):
        self.assertEqual(len(canvas_shapes(self.canvas)), 6)

    def test_save_by_extension(self):
        with tempfile.TemporaryDirectory() as directory:
            for extension, start in [(".pdf", b"%PDF"), (".png", b"\x89PNG"),
                                     (".svg", b"<?xml")]:
                path = os.path.join(directory, "drawing" + extension.upper())
                save(self.canvas, path)
                with open(path, "rb") as f:
                    self.assertTrue(f.read().startswith(start))
            with self.assertRaises(ValueError):
                save(self.canvas, os.path.join(directory, "drawing.jpg"))


class NumTest(unittest.TestCase):
    def test_trims_zeros(self):
        self.assertEqual([num(x) for x in (0, 10, 0.75, 1 / 3, math.pi * 100)],
                         ["0", "10", "0.75", "0.333", "314.159"])


if __name__ == "__main__":
    unittest.main()
