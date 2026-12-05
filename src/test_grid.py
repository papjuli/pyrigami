"""
Tests for snapping to the grids.

Run with: python -m unittest
"""

import math
import random
import unittest
from fractions import Fraction

from .app import (GRID_SIZE, NO_GRID, SQUARE_GRID, TRIANGLE_GRID,
                  TRIANGLE_ROW_HEIGHT, VERTICAL_TRIANGLE_GRID, grid_lines,
                  snap_to_grid)


class TriangleGridTest(unittest.TestCase):
    def test_snaps_to_nearest_point(self):
        points = [(GRID_SIZE * (col + row % 2 / 2), TRIANGLE_ROW_HEIGHT * row)
                  for row in range(-2, 40) for col in range(-2, 50)]
        rng = random.Random(0)
        for _ in range(2000):
            p = (rng.uniform(0, 900), rng.uniform(0, 650))
            nearest = min(points, key=lambda q: math.dist(p, q))
            self.assertEqual(snap_to_grid(*p, TRIANGLE_GRID), nearest)

    def test_triangles_are_equilateral(self):
        a = snap_to_grid(0, 0, TRIANGLE_GRID)
        b = snap_to_grid(GRID_SIZE, 0, TRIANGLE_GRID)
        c = snap_to_grid(GRID_SIZE / 2, TRIANGLE_ROW_HEIGHT, TRIANGLE_GRID)
        for p, q in [(a, b), (b, c), (c, a)]:
            self.assertAlmostEqual(math.dist(p, q), GRID_SIZE, places=9)

    def test_points_in_line_are_exactly_in_line(self):
        # CGAL's predicates are exact, so any rounding error would make a
        # corner out of a grid point in the middle of a slanted side.
        for direction in (1, -1):
            line = [snap_to_grid(400 + direction * GRID_SIZE * k / 2,
                                 TRIANGLE_ROW_HEIGHT * (4 + k), TRIANGLE_GRID)
                    for k in range(0, 200, 7)]
            for p, q, r in zip(line, line[1:], line[2:]):
                (px, py), (qx, qy), (rx, ry) = [map(Fraction, s)
                                                for s in (p, q, r)]
                self.assertEqual((qx - px) * (ry - py) - (rx - px) * (qy - py),
                                 0)


class VerticalTriangleGridTest(unittest.TestCase):
    def test_is_the_triangle_grid_turned(self):
        rng = random.Random(1)
        for _ in range(500):
            x, y = rng.uniform(0, 900), rng.uniform(0, 650)
            a, b = snap_to_grid(x, y, VERTICAL_TRIANGLE_GRID)
            self.assertEqual((b, a), snap_to_grid(y, x, TRIANGLE_GRID))

    def test_points_in_a_column_are_vertical(self):
        a = snap_to_grid(0, 0, VERTICAL_TRIANGLE_GRID)
        b = snap_to_grid(0, GRID_SIZE, VERTICAL_TRIANGLE_GRID)
        self.assertEqual(a[0], b[0])
        self.assertEqual(b[1] - a[1], GRID_SIZE)

    def test_has_vertical_lines(self):
        lines = grid_lines(VERTICAL_TRIANGLE_GRID, 0, 0, 100, 100)
        self.assertTrue(any(x1 == x2 for x1, _, x2, _ in lines))
        self.assertTrue(any(y1 != y2 and x1 != x2 for x1, y1, x2, y2 in lines))


class OtherGridsTest(unittest.TestCase):
    def test_square_grid(self):
        self.assertEqual(snap_to_grid(29, 31, SQUARE_GRID), (20, 40))

    def test_no_grid(self):
        self.assertEqual(snap_to_grid(29.5, 31.25, NO_GRID), (29.5, 31.25))


if __name__ == "__main__":
    unittest.main()
