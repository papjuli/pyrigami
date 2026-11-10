"""
Tests for the fold-and-cut crease pattern, using the checks in fold_check.py.

Run with: python -m unittest
"""

import math
import random
import unittest

from shapely import LineString, unary_union

from app import (FOLD_AND_CUT, GRID_SIZE, MOUNTAIN_VALLEY, TRIANGLE_ROW_HEIGHT,
                 compute_creases)
from fold_check import (folding_problems, kawasaki_problems,
                        mountain_valley_problems)
from geometry import signed_area

WIDTH, HEIGHT = 900, 650


def star(cx, cy, n, r1, r2, rotation=0.13):
    return [(cx + r * math.cos(rotation + math.pi * i / n),
             cy + r * math.sin(rotation + math.pi * i / n))
            for i, r in enumerate([r1, r2] * n)]


def comb(x, y):
    points = [(x, y)]
    for i in range(5):
        left = x + 60 * i
        points += [(left + 30, y), (left + 30, y + 160),
                   (left + 60, y + 160), (left + 60, y)]
    points += [(x + 330, y), (x + 330, y - 60), (x, y - 60)]
    return points if signed_area(points) > 0 else points[::-1]


def random_polygon(seed):
    """A random polygon that is star-shaped around the middle of the paper."""
    rng = random.Random(seed)
    angles = sorted(rng.uniform(0, 2 * math.pi)
                    for _ in range(rng.randint(5, 12)))
    return [(450 + r * math.cos(a), 330 + r * math.sin(a))
            for a in angles for r in [rng.uniform(80, 260)]]


def tri(points):
    """Triangle grid points, given as (column, row) pairs."""
    return [(GRID_SIZE * (col + row % 2 / 2), TRIANGLE_ROW_HEIGHT * row)
            for col, row in points]


SCENES = {
    "square": [[(300, 200), (500, 200), (500, 400), (300, 400)]],
    "rectangle": [[(240, 240), (600, 240), (600, 400), (240, 400)]],
    "L": [[(200, 160), (500, 160), (500, 260), (300, 260), (300, 480),
           (200, 480)]],
    "hole and parts": [[(100, 100), (380, 100), (380, 380), (100, 380)],
                       [(180, 180), (300, 180), (300, 300), (180, 300)],
                       [(480, 200), (580, 200), (580, 300), (480, 300)],
                       [(660, 200), (760, 200), (760, 300), (660, 300)]],
    "irregular": [[(220, 180), (520, 140), (640, 360), (430, 300),
                   (380, 500), (180, 420)]],
    "star": [star(450, 330, 7, 260, 110)],
    "comb": [comb(250, 260)],
    "hexagon with hole": [tri([(14, 6), (26, 6), (32, 18), (26, 30), (14, 30),
                               (8, 18)]),
                          tri([(18, 14), (22, 14), (24, 18), (22, 22),
                               (18, 22), (16, 18)])],
    "star of David": [tri([(20, 4), (22, 10), (26, 10), (24, 16), (26, 22),
                           (22, 22), (20, 28), (18, 22), (14, 22), (16, 16),
                           (14, 10), (18, 10)])],
    # Its slanted sides have vertices in the middle, which only works if
    # they are exactly in line.
    "triangle grid in line": [tri([(15, 8), (20, 8), (25, 8), (22, 14),
                                   (20, 18), (17, 14)])],
}
SCENES.update({f"random {seed}": [random_polygon(seed)] for seed in range(7)})


# Scenes whose crease pattern has no valid mountain/valley assignment at all,
# if each perpendicular has to be folded.
# Telling this apart is the solver's job, so this guards against it giving
# up its constraints too.
NOT_FLAT_FOLDABLE = {"random 5"}


class FoldAndCutTest(unittest.TestCase):
    def creases(self, polygons):
        skeleton, perpendiculars, _, errors = compute_creases(
            polygons, FOLD_AND_CUT, WIDTH, HEIGHT)
        self.assertEqual(errors, [])
        self.assertTrue(all(finished for _, finished in perpendiculars),
                        "some perpendiculars never finish")
        return skeleton + [polyline for polyline, _ in perpendiculars]

    def test_scenes_fold_and_cut(self):
        for name, polygons in SCENES.items():
            with self.subTest(name):
                creases = self.creases(polygons)
                self.assertEqual(
                    folding_problems(polygons, creases, WIDTH, HEIGHT), [])
                self.assertEqual(kawasaki_problems(creases, WIDTH, HEIGHT), [])

    def test_perpendiculars_do_not_overlap(self):
        for name, polygons in SCENES.items():
            with self.subTest(name):
                _, perpendiculars, _, _ = compute_creases(
                    polygons, FOLD_AND_CUT, WIDTH, HEIGHT)
                lines = [LineString(p) for p, _ in perpendiculars]
                self.assertAlmostEqual(
                    unary_union(lines, grid_size=1e-6).length,
                    sum(line.length for line in lines), places=3)

    def test_checks_notice_a_missing_perpendicular(self):
        polygons = SCENES["square"]
        skeleton, perpendiculars, _, _ = compute_creases(
            polygons, FOLD_AND_CUT, WIDTH, HEIGHT)
        creases = skeleton + [polyline for polyline, _ in perpendiculars[1:]]
        self.assertNotEqual(
            folding_problems(polygons, creases, WIDTH, HEIGHT), [])
        self.assertNotEqual(kawasaki_problems(creases, WIDTH, HEIGHT), [])

    def test_mountain_valley_folds(self):
        for name, polygons in SCENES.items():
            with self.subTest(name):
                _, _, folds, _ = compute_creases(
                    polygons, MOUNTAIN_VALLEY, WIDTH, HEIGHT)
                if name in NOT_FLAT_FOLDABLE:
                    self.assertIsNone(folds)
                else:
                    self.assertIsNotNone(folds)
                    self.assertEqual(
                        mountain_valley_problems(folds, WIDTH, HEIGHT), [])

    def test_square_skeleton_is_mountain_folds(self):
        # The diagonals bisect convex angles inside and reflex ones outside.
        skeleton, _, folds, _ = compute_creases(
            SCENES["square"], MOUNTAIN_VALLEY, WIDTH, HEIGHT)
        assert folds is not None
        diagonals = unary_union([LineString(edge) for edge in skeleton])
        on_diagonals = [fold for a, b, fold in folds
                        if diagonals.distance(LineString((a, b))
                                              .interpolate(0.5, normalized=True)) < 1e-6]
        self.assertEqual(set(on_diagonals), {"M"})

    def test_check_notices_a_wrong_fold(self):
        _, _, folds, _ = compute_creases(
            SCENES["square"], MOUNTAIN_VALLEY, WIDTH, HEIGHT)
        assert folds is not None
        a, b, fold = folds[0]
        folds = [(a, b, "V" if fold == "M" else "M")] + folds[1:]
        self.assertNotEqual(mountain_valley_problems(folds, WIDTH, HEIGHT), [])


if __name__ == "__main__":
    unittest.main()
