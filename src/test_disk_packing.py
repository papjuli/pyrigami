"""
Tests for the disk-packing method of fold-and-cut, in disk_packing.py.

Run with: python -m unittest
The app tests need a display, and are skipped without one.
"""

import math
import re
import unittest

import numpy as np
from shapely import LineString, Point, Polygon

from . import disk_packing
from .app import DISK_CREASES, DISK_PACKING
from .disk_packing import (BISECTOR, PERPENDICULAR, SINK, Molecule,
                           apollonius, disk_method, disk_method_problem,
                           offset_ring, touch)
from .fold_check import folding_problems, kawasaki_problems
from .geometry import signed_area
from .test_edit_vertices import AppTest
from .test_fold_and_cut import HEIGHT, SCENES, WIDTH

# The scenes whose folding is checked: an L, with a reflex corner, a hole,
# whose ring between the hexagons is folded in step 7, and corners in
# line. Folding the others works too, but takes minutes.
FOLDED = ["square", "L", "hexagon with hole", "triangle grid in line"]
# Checking Kawasaki's condition for the star's 29000 creases works too, but
# takes as long as all the other checks here.
SLOW = {"star"}


def corner(a, ra, b, rb, r):
    """The centre of a disk of radius r touching disks (a, ra) and (b, rb),
    on the left of a -> b."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    d = math.dist(a, b)
    along = (d * d + (ra + r) ** 2 - (rb + r) ** 2) / (2 * d)
    u = (b - a) / d
    return a + along * u + math.sqrt((ra + r) ** 2 - along ** 2) * np.array([-u[1], u[0]])


def interior_problems(molecule):
    """kawasaki_problems() for a molecule's creases, at the vertices inside
    it, as the ones on its edges are only part of a crease vertex."""
    edges = Polygon(molecule.corners).boundary
    problems = kawasaki_problems([(a, b) for a, b, _ in molecule.creases],
                                 1000, 1000)
    inside = []
    for p in problems:
        match = re.search(r"\((\S+), (\S+)\)", p)
        assert match is not None
        if edges.distance(Point(*map(float, match.groups()))) > 0.5:
            inside.append(p)
    return inside


class ApolloniusTest(unittest.TestCase):
    def test_circle_between_three_equal_circles(self):
        corners = [(0, 0), (2, 0), (1, math.sqrt(3))]
        circles = apollonius(corners[0], 1, corners[1], 1, corners[2], 1)
        centre, radius = max(circles, key=lambda circle: circle[1])
        self.assertAlmostEqual(radius, 2 / math.sqrt(3) - 1)
        np.testing.assert_allclose(centre, (1, 1 / math.sqrt(3)))

    def test_circles_touch_from_outside(self):
        disks = [((0, 0), 3), ((7, 1), 2), ((2, 6), 1.5)]
        # The ones with negative radii touch them from inside.
        circles = [(centre, radius) for centre, radius
                   in apollonius(*[x for disk in disks for x in disk])
                   if radius > 0]
        self.assertTrue(circles)
        for centre, radius in circles:
            for c, r in disks:
                self.assertAlmostEqual(math.dist(centre, c), radius + r)


class MoleculeTest(unittest.TestCase):
    def check_perpendiculars(self, molecule):
        """The perpendiculars meet the molecule's edges at right angles,
        where the disks touch."""
        n = len(molecule.corners)
        feet = set()
        for a, b, kind in molecule.creases:
            if kind != PERPENDICULAR:
                continue
            for i in range(n):
                c1, c2 = molecule.corners[i], molecule.corners[(i + 1) % n]
                edge = LineString([c1, c2])
                if edge.distance(Point(b)) < 1e-9:
                    r1, r2 = molecule.radii[i], molecule.radii[(i + 1) % n]
                    np.testing.assert_allclose(b, touch(c1, r1, c2, r2))
                    self.assertAlmostEqual(
                        np.dot(np.subtract(b, a), np.subtract(c2, c1)), 0)
                    feet.add(i)
        self.assertEqual(feet, set(range(n)))

    def check_contours(self, molecule):
        """The corners of the sections are on the bisectors, so that
        sink-folding along them folds flat."""
        bisectors = [LineString([a, b]) for a, b, kind in molecule.creases
                     if kind == BISECTOR]
        for level in np.linspace(0, molecule.height, 23)[1:-1]:
            rings = molecule.contours(level)
            self.assertTrue(rings)
            for p in (p for ring in rings for p in ring):
                self.assertLess(min(b.distance(Point(p)) for b in bisectors),
                                1e-9)

    def test_triangle_is_a_rabbit_ear(self):
        # Sides 3, 4 and 5, so its incircle has radius 1.
        molecule = Molecule([(100, 100), (103, 100), (100, 104)], [1, 2, 3])
        self.assertIsNone(molecule.split)
        self.assertAlmostEqual(molecule.height, 1)
        self.check_perpendiculars(molecule)
        self.check_contours(molecule)
        self.assertEqual(interior_problems(molecule), [])

    def test_square_of_equal_disks_has_no_active_path(self):
        molecule = Molecule([(100, 100), (102, 100), (102, 102), (100, 102)],
                            [1, 1, 1, 1])
        self.assertIsNone(molecule.split)
        self.assertAlmostEqual(molecule.height, 1)
        self.check_perpendiculars(molecule)
        self.assertEqual(interior_problems(molecule), [])

    def test_quadrangle_splits_along_active_path(self):
        # Disks 1 and 3 nearly touch, so the active path joins them.
        a, b = (100, 100), (133, 100)
        radii = [12, 10, 8, 9]
        corners = [a, corner(b, radii[2], a, radii[0], radii[1]), b,
                   corner(a, radii[0], b, radii[2], radii[3])]
        self.assertGreater(signed_area(corners), 0)
        molecule = Molecule(corners, radii)
        assert molecule.split is not None
        s, i = molecule.split
        self.assertEqual(i % 2, 1)
        self.assertTrue(0 < s < 1)
        self.check_perpendiculars(molecule)
        self.check_contours(molecule)
        self.assertEqual(interior_problems(molecule), [])


class PackingTest(unittest.TestCase):
    def test_packings(self):
        for name, polygons in SCENES.items():
            with self.subTest(name):
                result = disk_method(polygons, WIDTH, HEIGHT)
                for region in result.regions:
                    self.check_region(region, result.eps)

    def check_region(self, region, eps):
        centres = np.array([d.centre for d in region.disks])
        radii = np.array([d.radius for d in region.disks])
        gaps = (np.hypot(*(centres[:, None] - centres[None]).transpose(2, 0, 1))
                - radii[:, None] - radii[None])
        np.fill_diagonal(gaps, np.inf)
        # No two disks overlap, and the ones joined touch.
        self.assertGreater(gaps.min(), -1e-9 * radii.max())
        for i, j in region.edges:
            self.assertLess(abs(gaps[i, j]), 1e-6)
        # The molecules are triangles and quadrangles of touching disks,
        # which tile the region.
        for m in region.molecules:
            n = len(m.corners)
            self.assertIn(n, (3, 4))
            for k in range(n):
                self.assertAlmostEqual(
                    math.dist(m.corners[k], m.corners[(k + 1) % n]),
                    m.radii[k] + m.radii[(k + 1) % n], places=6)
        self.assertAlmostEqual(
            sum(Polygon(m.corners).area for m in region.molecules)
            / region.area.area, 1, places=9)
        # Sink-folded evenly, until no part is higher than the ribbons.
        for m, levels in zip(region.molecules, region.sink_levels):
            if levels:
                spacing = levels[0]
                np.testing.assert_allclose(np.diff(levels, prepend=0), spacing)
                self.assertLessEqual(spacing, disk_packing.SINK_HEIGHT * eps)
                self.assertLessEqual(m.height - levels[-1], spacing + 1e-9)

    def test_problem(self):
        self.assertIsNone(disk_method_problem(SCENES["square"], WIDTH, HEIGHT))
        touching = [[(0, 100), (100, 100), (100, 200), (0, 200)]]
        self.assertIn("#2", disk_method_problem(SCENES["square"] + touching,
                                                WIDTH, HEIGHT) or "")


class FoldTest(unittest.TestCase):
    def test_kawasaki(self):
        for name, polygons in SCENES.items():
            if name in SLOW:
                continue
            with self.subTest(name):
                creases = [c for c, _ in disk_method(polygons, WIDTH,
                                                     HEIGHT).creases]
                self.assertEqual(kawasaki_problems(creases, WIDTH, HEIGHT), [])

    def test_scenes_fold_and_cut(self):
        for name in FOLDED:
            with self.subTest(name):
                creases = [c for c, _ in disk_method(SCENES[name], WIDTH,
                                                     HEIGHT).creases]
                self.assertEqual(
                    folding_problems(SCENES[name], creases, WIDTH, HEIGHT), [])

    def test_check_notices_missing_sink_folds(self):
        polygons = SCENES["square"]
        creases = [c for c, kind in disk_method(polygons, WIDTH, HEIGHT).creases
                   if kind != SINK]
        self.assertNotEqual(folding_problems(polygons, creases, WIDTH, HEIGHT),
                            [])

    def test_check_notices_missing_nesting_fold(self):
        # Step 7 folds along the hexagon's ribbon on the inside, bringing
        # the hole's edges down onto the line of the hexagon's.
        polygons = SCENES["hexagon with hole"]
        result = disk_method(polygons, WIDTH, HEIGHT)
        self.assertEqual(result.depth, 2)
        hexagon = np.array(polygons[0], dtype=float)
        rings = [disk_packing.closed(offset_ring(hexagon, side, result.eps))
                 for side in (1, -1)]
        inner = min(rings, key=lambda ring: Polygon(ring).area)
        creases = [c for c, _ in result.creases]
        kept = [c for c in creases
                if not (len(c) == len(inner) and np.allclose(c, inner))]
        self.assertEqual(len(kept), len(creases) - 1)
        self.assertNotEqual(folding_problems(polygons, kept, WIDTH, HEIGHT),
                            [])


class DiskModesTest(AppTest):
    def show(self, mode):
        self.app.mode_var.set(mode)
        self.app.compute_skeleton(silent=True)
        return self.app.status.cget("text")

    def test_packing(self):
        status = self.show(DISK_PACKING)
        self.assertIsNotNone(self.app.disks)
        self.assertIn("disks pack the paper", status)
        self.assertTrue(self.app.canvas.find_all())

    def test_creases(self):
        status = self.show(DISK_CREASES)
        self.assertIsNotNone(self.app.disks)
        self.assertIn("Mountain and valley aren't worked out", status)

    def test_polygon_touching_the_paper_edge(self):
        self.app.polygons = [[(0, 100), (100, 100), (100, 200), (0, 200)]]
        status = self.show(DISK_CREASES)
        self.assertIsNone(self.app.disks)
        self.assertIn("isn't inside the paper", status)


if __name__ == "__main__":
    unittest.main()
