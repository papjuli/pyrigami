"""
Tests for the plane graph and its faces.

Run with: python -m unittest
"""

import random
import unittest

from .plane_graph import PlaneGraph


def square(x0, y0, x1, y1):
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [(corners[i - 1], corners[i]) for i in range(4)]


def components(graph):
    parent = list(range(len(graph.vertices)))

    def find(v):
        while parent[v] != v:
            v = parent[v]
        return v

    for i, j in graph.edges:
        parent[find(i)] = find(j)
    return len({find(v) for v in range(len(graph.vertices))})


class PlaneGraphTest(unittest.TestCase):
    def bounded_areas(self, graph):
        return sorted(graph.area(f) for f in range(1, len(graph.faces)))

    def test_square(self):
        graph = PlaneGraph(square(0, 0, 10, 10))
        self.assertEqual(self.bounded_areas(graph), [100])
        unbounded = graph.faces[0]
        self.assertIsNone(unbounded.outer)
        self.assertEqual(len(unbounded.holes), 1)

    def test_crossing_segments_are_split(self):
        graph = PlaneGraph(square(0, 0, 10, 10)
                           + [((0, 0), (10, 10)), ((10, 0), (0, 10))])
        self.assertEqual(len(graph.vertices), 5)
        self.assertEqual(self.bounded_areas(graph), [25, 25, 25, 25])

    def test_hole(self):
        graph = PlaneGraph(square(0, 0, 10, 10) + square(3, 3, 6, 6))
        self.assertEqual(self.bounded_areas(graph), [9, 91])
        holed = next(face for face in graph.faces[1:] if face.holes)
        self.assertEqual(sorted(graph.points(holed.holes[0])),
                         [(3, 3), (3, 6), (6, 3), (6, 6)])

    def test_side_by_side(self):
        graph = PlaneGraph(square(0, 0, 4, 4) + square(6, 0, 10, 4))
        self.assertEqual(self.bounded_areas(graph), [16, 16])
        self.assertEqual(len(graph.faces[0].holes), 2)

    def test_dangling_edges(self):
        graph = PlaneGraph(square(0, 0, 10, 10)
                           + [((5, 0), (5, 4)), ((2, 2), (3, 3))])
        self.assertEqual(self.bounded_areas(graph), [100])
        inside = graph.faces[1]
        assert inside.outer is not None
        # Five pieces of the sides, as the dangle splits one, and the dangle
        # both ways.
        self.assertEqual(len(inside.outer), 7)
        self.assertEqual(len(inside.holes), 1)  # around the loose segment

    def test_labels(self):
        graph = PlaneGraph([((0, 0), (10, 0)), ((5, 0), (15, 0))],
                           labels=["a", "b"])
        labels = {tuple(sorted(graph.vertices[v][0] for v in edge)): label
                  for edge, label in zip(graph.edges, graph.labels)}
        self.assertEqual(labels, {(0, 5): {"a"}, (5, 10): {"a", "b"},
                                  (10, 15): {"b"}})

    def test_random_segments(self):
        rng = random.Random(1)
        for trial in range(300):
            segments = [((rng.uniform(0, 10), rng.uniform(0, 10)),
                         (rng.uniform(0, 10), rng.uniform(0, 10)))
                        for _ in range(rng.randint(1, 12))]
            if trial % 3 == 0:
                # Horizontal ones on whole numbers, to get overlaps and
                # segments ending on others.
                segments += [((round(a[0]), round(a[1])),
                              (round(b[0]), round(a[1])))
                             for a, b in segments]
            with self.subTest(trial):
                graph = PlaneGraph(segments + square(-1, -1, 11, 11))
                self.assertEqual(len(graph.vertices) - len(graph.edges)
                                 + len(graph.faces), 1 + components(graph))
                areas = self.bounded_areas(graph)
                self.assertGreater(min(areas), 0)
                # The faces tile the square, which only works out if every
                # hole went to the face around it.
                self.assertAlmostEqual(sum(areas), 144, places=6)


if __name__ == "__main__":
    unittest.main()
