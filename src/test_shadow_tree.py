"""
Tests for the shadow tree and the perpendiculars that hanging it leaves
unfolded.

Run with: python -m unittest
"""

import math
import unittest

from .app import CORRIDORS, compute_creases
from .corridors import find_corridors
from .shadow_tree import hangings, shadow_tree, split_perpendiculars
from .test_fold_and_cut import HEIGHT, SCENES, WIDTH

PAPER = (0, 0, WIDTH, HEIGHT)


def length(segments):
    return sum(math.dist(a, b) for a, b in segments)


def tree_of(corridors):
    """The shadow tree of corridors that have one."""
    tree = shadow_tree(corridors)
    assert tree is not None
    return tree


def hangings_of(corridors):
    """The hangings of corridors that have a shadow tree."""
    result = hangings(corridors)
    assert result is not None
    return result


class ShadowTreeTest(unittest.TestCase):
    def test_two_lines(self):
        # A strip between two half-planes: hanging from either line leaves
        # the other one unfolded.
        lines = [[(300, 0), (300, HEIGHT)], [(500, 0), (500, HEIGHT)]]
        corridors = find_corridors(lines, PAPER)
        vertices, segments = tree_of(corridors)
        self.assertEqual(len(vertices), 2)
        self.assertEqual(len(segments), 1)
        unfolded = {frozenset(x for x, _ in segment)
                    for hanging in hangings_of(corridors) for segment in hanging}
        self.assertEqual(unfolded, {frozenset({300}), frozenset({500})})

    def test_node_with_three_perpendiculars(self):
        # A node at (450, 300) with perpendiculars up, left and right, and a
        # line below it. Hung from the line, the node's corridor leading up
        # is the strip between the line and the left and right ones, which
        # stay unfolded, while the one going up stays folded.
        lines = [[(450, 300), (450, 0)], [(450, 300), (0, 300)],
                 [(450, 300), (WIDTH, 300)], [(0, 500), (WIDTH, 500)]]
        corridors = find_corridors(lines, PAPER)
        vertices, segments = tree_of(corridors)
        self.assertEqual((len(vertices), len(segments)), (2, 1))
        both = hangings_of(corridors)
        self.assertEqual([length(h) for h in both], [WIDTH, WIDTH])
        from_line = next(h for h in both
                         if all(y == 300 for (_, y), _ in h))
        folded, unfolded = split_perpendiculars(lines, from_line)
        self.assertEqual(folded, [lines[0], lines[3]])
        self.assertEqual(sorted(unfolded), sorted(lines[1:3]))

    def test_perpendicular_sticking_into_a_corridor(self):
        # The corridor right of the line wraps around the perpendicular
        # sticking into it, which has it on both sides, so it stays folded.
        lines = [[(300, 0), (300, HEIGHT)], [(600, 300), (WIDTH, 300)]]
        corridors = find_corridors(lines, PAPER)
        vertices, segments = tree_of(corridors)
        self.assertEqual((len(vertices), len(segments)), (2, 1))
        self.assertEqual(sorted(length(h) for h in hangings_of(corridors)),
                         [0, HEIGHT])

    def test_no_perpendiculars(self):
        self.assertEqual(hangings(find_corridors([], PAPER)), [[]])

    def test_circular_corridors_have_no_tree(self):
        loop = [(300, 200), (600, 200), (600, 450), (300, 450), (300, 200)]
        corridors = find_corridors([loop], PAPER)
        self.assertIsNone(shadow_tree(corridors))
        self.assertIsNone(hangings(corridors))

    def test_scenes(self):
        for name, polygons in SCENES.items():
            with self.subTest(name):
                corridors = compute_creases(polygons, CORRIDORS,
                                            WIDTH, HEIGHT).corridors
                tree = shadow_tree(corridors)
                if name == "star of David":
                    self.assertIsNone(tree)
                    continue
                assert tree is not None
                vertices, _ = tree
                self.assertEqual(len(hangings_of(corridors)),
                                 max(len(vertices), 1))


if __name__ == "__main__":
    unittest.main()
