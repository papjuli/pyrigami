"""
Tests for adding a vertex to a polygon by pressing on one of its edges, and
for the right-click menu removing a vertex or a polygon.

Run with: python -m unittest
The tests driving the app need a display, and are skipped without one.
"""

import tkinter as tk
import unittest
from types import SimpleNamespace

from .app import (EDGE_RADIUS, INSIDE, PolygonApp, View, nearest_edge,
                  polygon_at)

SQUARE = [(100, 100), (200, 100), (200, 200), (100, 200)]
PENTAGON = [(100, 100), (140, 60), (200, 100), (200, 200), (100, 200)]
# A big square with a hole, with an island in the hole, and a separate part.
OUTER = [(300, 100), (700, 100), (700, 500), (300, 500)]
HOLE = [(360, 160), (640, 160), (640, 440), (360, 440)]
ISLAND = [(460, 260), (540, 260), (540, 340), (460, 340)]


def event(x, y):
    return SimpleNamespace(x=x, y=y)


class NearestEdgeTest(unittest.TestCase):
    def test_finds_edge_within_radius(self):
        self.assertEqual(nearest_edge([SQUARE], 150, 103, EDGE_RADIUS), (0, 0))
        self.assertEqual(nearest_edge([SQUARE], 197, 150, EDGE_RADIUS), (0, 1))

    def test_finds_closing_edge(self):
        # The edge from the last vertex back to the first.
        self.assertEqual(nearest_edge([SQUARE], 102, 150, EDGE_RADIUS), (0, 3))

    def test_none_beyond_radius(self):
        self.assertIsNone(nearest_edge([SQUARE], 150, 107, EDGE_RADIUS))
        self.assertIsNone(nearest_edge([SQUARE], 150, 150, EDGE_RADIUS))
        # Past the end of an edge, along its line.
        self.assertIsNone(nearest_edge([SQUARE], 93, 100, EDGE_RADIUS))

    def test_picks_nearest_edge(self):
        self.assertEqual(nearest_edge([SQUARE], 103, 101, EDGE_RADIUS), (0, 0))
        self.assertEqual(nearest_edge([SQUARE], 101, 103, EDGE_RADIUS), (0, 3))

    def test_picks_nearest_polygon(self):
        hole = [(110, 110), (110, 190), (190, 190), (190, 110)]
        self.assertEqual(
            nearest_edge([SQUARE, hole], 150, 106, EDGE_RADIUS), (1, 3))
        self.assertEqual(
            nearest_edge([SQUARE, hole], 150, 104, EDGE_RADIUS), (0, 0))


class PolygonAtTest(unittest.TestCase):
    polygons = [OUTER, HOLE, ISLAND, SQUARE]

    def test_innermost_polygon_around_point(self):
        self.assertEqual(polygon_at(self.polygons, 320, 300), 0)  # filled
        self.assertEqual(polygon_at(self.polygons, 400, 300), 1)  # in hole
        self.assertEqual(polygon_at(self.polygons, 500, 300), 2)  # island
        self.assertEqual(polygon_at(self.polygons, 150, 150), 3)

    def test_polygon_with_edge_near_point(self):
        # Just outside the hole, so inside only the outer square, but at
        # the hole's edge.
        self.assertEqual(polygon_at(self.polygons, 357, 300), 1)
        # Just outside the outer square.
        self.assertEqual(polygon_at(self.polygons, 297, 300), 0)

    def test_none_outside_polygons(self):
        self.assertIsNone(polygon_at(self.polygons, 250, 300))
        self.assertIsNone(polygon_at(self.polygons, 800, 600))


class AppTest(unittest.TestCase):
    """Clicking on the app, with the polygons given, on the square grid."""
    polygons = [SQUARE]

    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as e:
            self.skipTest(f"no display: {e}")
        self.root.withdraw()
        self.app = PolygonApp(self.root)
        # At 100%, with the paper's corner at the canvas's, so that the
        # tests click at the points of the plane.
        self.app.view = View()
        self.app.polygons = [list(poly) for poly in self.polygons]

    def tearDown(self):
        self.root.destroy()

    def pick(self, mode):
        """Pick the mode from the Show menu, as a click on it would."""
        menu = self.app.mode_menu
        for i in range(menu.index(tk.END) + 1):
            if (menu.type(i) == "radiobutton"
                    and menu.entrycget(i, "label") == mode):
                menu.invoke(i)
                return
        self.fail(f"no {mode!r} in the Show menu")


class AddVertexTest(AppTest):

    def test_press_on_edge_adds_vertex_at_grid_point(self):
        self.app.on_press(event(141, 102))
        self.app.on_release(event(141, 102))
        self.assertEqual(self.app.polygons,
                         [[(100, 100), (140, 100), (200, 100), (200, 200),
                           (100, 200)]])

    def test_drag_moves_new_vertex(self):
        self.app.on_press(event(141, 102))
        self.app.on_drag(event(150, 80))
        self.app.on_drag(event(143, 61))
        self.app.on_release(event(143, 61))
        self.assertEqual(self.app.polygons,
                         [[(100, 100), (140, 60), (200, 100), (200, 200),
                           (100, 200)]])

    def test_closing_edge_vertex_goes_last(self):
        self.app.on_press(event(102, 141))
        self.app.on_release(event(102, 141))
        self.assertEqual(self.app.polygons, [SQUARE + [(100, 140)]])

    def test_waits_to_move_off_the_edges_end(self):
        # Near the corner, but not near enough to grab it, the press snaps
        # onto the corner itself, which mustn't be repeated.
        self.app.on_press(event(109, 101))
        self.assertEqual(self.app.polygons, [SQUARE])
        self.app.on_drag(event(112, 98))
        self.app.on_release(event(112, 98))
        self.assertEqual(self.app.polygons,
                         [[(100, 100), (120, 100), (200, 100), (200, 200),
                           (100, 200)]])

    def test_click_at_edges_end_adds_nothing(self):
        self.app.on_press(event(109, 101))
        self.app.on_release(event(109, 101))
        self.app.on_drag(event(150, 150))  # a stray motion event
        self.assertEqual(self.app.polygons, [SQUARE])
        self.assertEqual(self.app.points, [])

    def test_press_on_vertex_still_moves_it(self):
        self.app.on_press(event(103, 102))
        self.app.on_drag(event(81, 79))
        self.app.on_release(event(81, 79))
        self.assertEqual(self.app.polygons, [[(80, 80)] + SQUARE[1:]])

    def test_press_elsewhere_still_draws(self):
        self.app.on_press(event(141, 139))
        self.assertEqual(self.app.polygons, [SQUARE])
        self.assertEqual(self.app.points, [(140, 140)])

    def test_shown_skeleton_follows_new_vertex(self):
        self.pick(INSIDE)
        self.app.on_press(event(141, 102))
        self.app.on_drag(event(143, 61))
        self.app.on_release(event(143, 61))
        self.assertTrue(any((140, 60) in arc
                            for arc in self.app.skeleton_edges))



class RightClickMenuTest(AppTest):
    polygons = [PENTAGON]

    def entries(self, x, y):
        """The menu's entries when right-clicking (x, y), as
        (label, enabled) pairs, or None if no menu shows."""
        menu = self.app.menu
        if not self.app.fill_menu(x, y):
            return None
        last = menu.index(tk.END)
        assert last is not None  # the menu has entries
        return [(menu.entrycget(i, "label"),
                 menu.entrycget(i, "state") != tk.DISABLED)
                for i in range(last + 1)]

    def choose(self, x, y, label):
        """Right-click (x, y) and choose the menu entry with that label."""
        labels = [label for label, _ in self.entries(x, y) or []]
        self.app.menu.invoke(labels.index(label))

    def test_at_vertex_offers_vertex_and_polygon(self):
        self.assertEqual(self.entries(141, 62),
                         [("Remove vertex", True),
                          ("Remove polygon #1", True)])

    def test_remove_vertex(self):
        self.choose(141, 62, "Remove vertex")
        self.assertEqual(self.app.polygons, [SQUARE])

    def test_remove_polygon_at_vertex(self):
        self.app.polygons.append(list(OUTER))
        self.choose(141, 62, "Remove polygon #1")
        self.assertEqual(self.app.polygons, [OUTER])

    def test_on_edge_or_inside_offers_polygon(self):
        self.app.polygons += [list(OUTER), list(HOLE)]
        self.assertEqual(self.entries(202, 150),
                         [("Remove polygon #1", True)])
        self.assertEqual(self.entries(500, 300),
                         [("Remove polygon #3", True)])
        self.choose(320, 300, "Remove polygon #2")
        self.assertEqual(self.app.polygons, [PENTAGON, HOLE])

    def test_triangle_can_only_lose_whole_polygon(self):
        triangle = [(100, 100), (200, 100), (150, 200)]
        self.app.polygons = [list(triangle)]
        self.assertEqual(self.entries(101, 99),
                         [("Remove vertex", False),
                          ("Remove polygon #1", True)])
        self.assertIn("three vertices", self.app.status.cget("text"))
        self.app.menu.invoke(0)
        self.assertEqual(self.app.polygons, [triangle])
        self.choose(101, 99, "Remove polygon #1")
        self.assertEqual(self.app.polygons, [])

    def test_points_being_drawn(self):
        self.app.points = [(300, 300), (360, 300), (360, 360)]
        self.assertEqual(self.entries(361, 302),
                         [("Remove point", True),
                          ("Remove unfinished polygon", True)])
        self.choose(361, 302, "Remove point")
        self.assertEqual(self.app.points, [(300, 300), (360, 360)])
        self.choose(301, 301, "Remove unfinished polygon")
        self.assertEqual(self.app.points, [])
        self.assertEqual(self.app.polygons, [PENTAGON])

    def test_no_menu_away_from_polygons(self):
        self.app.points = [(300, 300), (360, 300)]
        for x, y in [(250, 150), (330, 300), (800, 600)]:
            self.assertIsNone(self.entries(x, y))

    def test_no_menu_while_dragging(self):
        self.app.on_press(event(101, 101))  # grabs a vertex
        self.assertIsNone(self.entries(141, 62))
        self.assertIsNone(self.entries(150, 150))
        self.app.on_release(event(101, 101))
        self.app.on_press(event(202, 141))  # on an edge: adds a vertex
        self.assertIsNone(self.entries(201, 141))
        self.app.on_release(event(202, 141))
        self.assertIsNotNone(self.entries(201, 141))

    def test_shown_skeleton_follows_removal(self):
        self.pick(INSIDE)
        self.assertTrue(any((140, 60) in arc
                            for arc in self.app.skeleton_edges))
        self.choose(141, 62, "Remove vertex")
        self.assertFalse(any((140, 60) in arc
                             for arc in self.app.skeleton_edges))
        self.assertTrue(any((100, 100) in arc
                            for arc in self.app.skeleton_edges))

    def test_removing_last_polygon_takes_skeleton_away(self):
        self.pick(INSIDE)
        self.choose(150, 150, "Remove polygon #1")
        self.assertEqual(self.app.skeleton_edges, [])

    def test_bound_to_right_button(self):
        right = ("<Button-2>" if self.root.tk.call("tk", "windowingsystem")
                 == "aqua" else "<Button-3>")
        self.assertIn(right, self.app.canvas.bind())


if __name__ == "__main__":
    unittest.main()
