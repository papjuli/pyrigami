"""
Tests for finding the corridors of the straight skeleton method.

Run with: python -m unittest
"""

import unittest
from collections import Counter

from app import FOLD_AND_CUT, compute_creases
from corridors import find_corridors
from test_fold_and_cut import HEIGHT, SCENES, WIDTH


def loop(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]


def shapes(corridors):
    return Counter((c.shape, c.circular) for c in corridors)


class CorridorTest(unittest.TestCase):
    def test_strip(self):
        corridors = find_corridors([[(300, 0), (300, HEIGHT)],
                                    [(500, 0), (500, HEIGHT)]], WIDTH, HEIGHT)
        self.assertEqual(shapes(corridors), {("half-plane", False): 2,
                                             ("strip", False): 1})
        strip = next(c for c in corridors if c.shape == "strip")
        self.assertAlmostEqual(strip.area, 200 * HEIGHT)
        self.assertEqual(len(strip.neighbours), 2)

    def test_walls_through_a_node(self):
        # A wall can bend at a node, as perpendiculars from it do.
        corridors = find_corridors([[(450, 0), (450, 300)],
                                    [(450, 300), (0, 300)]], WIDTH, HEIGHT)
        self.assertEqual(shapes(corridors), {("half-plane", False): 2})

    def test_closed_walls(self):
        corridors = find_corridors([loop(300, 200, 600, 450),
                                    loop(400, 280, 500, 370)], WIDTH, HEIGHT)
        self.assertEqual(shapes(corridors), {("punctured plane", True): 2,
                                             ("annulus", True): 1})
        annulus = next(c for c in corridors if c.shape == "annulus")
        self.assertAlmostEqual(annulus.area, 300 * 250 - 100 * 90)
        self.assertEqual(len(annulus.neighbours), 2)

    def test_no_perpendiculars(self):
        corridors = find_corridors([], WIDTH, HEIGHT)
        self.assertEqual(shapes(corridors), {("plane", False): 1})

    def test_scenes(self):
        for name, polygons in SCENES.items():
            with self.subTest(name):
                perpendiculars = compute_creases(
                    polygons, FOLD_AND_CUT, WIDTH, HEIGHT).perpendiculars
                corridors = find_corridors([p for p, _ in perpendiculars],
                                           WIDTH, HEIGHT)
                self.assertAlmostEqual(sum(c.area for c in corridors),
                                       WIDTH * HEIGHT, places=3)
                self.assertTrue(all(c.shape for c in corridors))
                # Only the symmetric star of David on the triangle grid has
                # perpendiculars closing up into a loop.
                self.assertEqual(any(c.circular for c in corridors),
                                 name == "star of David")


if __name__ == "__main__":
    unittest.main()
