"""
Tests for undoing changes to the scene, one at a time, and redoing them.

Run with: python -m unittest
The tests need a display, and are skipped without one.
"""

import tkinter as tk
import unittest

from .test_edit_vertices import PENTAGON, SQUARE, AppTest, event

TRIANGLE = [(300, 300), (400, 300), (340, 380)]


class EditTest(AppTest):
    """Clicking and dragging on the app, starting with nothing drawn."""
    polygons = []

    def click(self, x, y):
        self.app.on_press(event(x, y))
        self.app.on_release(event(x, y))

    def drag(self, *points):
        """Press at the first point, drag through the others, release."""
        self.app.on_press(event(*points[0]))
        for p in points[1:]:
            self.app.on_drag(event(*p))
        self.app.on_release(event(*points[-1]))

    def draw(self, polygon):
        """Draw and close a polygon by clicking."""
        for p in polygon + polygon[:1]:
            self.click(*p)

    def undo_enabled(self):
        return str(self.app.undo_button.cget("state")) != tk.DISABLED

    def redo_enabled(self):
        return str(self.app.redo_button.cget("state")) != tk.DISABLED

    def state(self):
        return self.app.polygons, self.app.points


class UndoTest(EditTest):
    def test_button(self):
        self.assertEqual(self.app.undo_button.cget("text"), "Undo")
        self.assertFalse(self.undo_enabled())
        self.click(300, 300)
        self.assertTrue(self.undo_enabled())
        self.app.undo()
        self.assertFalse(self.undo_enabled())
        self.assertEqual(self.app.points, [])

    def test_ctrl_z(self):
        self.assertIn("<Control-Key-z>", self.root.bind())

    def test_nothing_to_undo(self):
        self.app.polygons = [list(SQUARE)]
        self.app.undo()
        self.assertEqual(self.app.polygons, [SQUARE])

    def test_undoes_drawing_in_reverse(self):
        self.draw(TRIANGLE)
        self.assertEqual(self.app.polygons, [TRIANGLE])
        self.app.undo()  # closing
        self.assertEqual(self.app.polygons, [])
        self.assertEqual(self.app.points, TRIANGLE)
        self.assertEqual(self.app.status.cget("text"),
                         "Undid closing polygon #1.")
        self.app.undo()
        self.assertEqual(self.app.points, TRIANGLE[:2])
        self.app.undo()
        self.app.undo()
        self.assertEqual(self.app.points, [])
        self.assertFalse(self.undo_enabled())

    def test_repeated_click_is_no_change(self):
        self.click(300, 300)
        self.click(301, 302)  # snaps to the same point
        self.assertEqual(len(self.app.history), 1)

    def test_whole_drag_is_one_change(self):
        self.app.polygons = [list(SQUARE)]
        self.drag((101, 101), (90, 90), (80, 70), (61, 59))
        self.assertEqual(self.app.polygons, [[(60, 60)] + SQUARE[1:]])
        self.app.undo()
        self.assertEqual(self.app.polygons, [SQUARE])
        self.assertEqual(self.app.status.cget("text"),
                         "Undid moving a vertex.")
        self.assertFalse(self.undo_enabled())

    def test_drag_back_to_start_is_no_change(self):
        self.app.polygons = [list(SQUARE)]
        self.drag((101, 101), (60, 60), (99, 102))
        self.assertEqual(self.app.history, [])
        self.drag((101, 101))  # a click on a vertex
        self.assertEqual(self.app.history, [])

    def test_adding_vertex_and_dragging_it_is_one_change(self):
        self.app.polygons = [list(SQUARE)]
        self.drag((141, 102), (150, 80), (143, 61))
        self.assertEqual(self.app.polygons, [PENTAGON])
        self.app.undo()
        self.assertEqual(self.app.polygons, [SQUARE])
        self.assertFalse(self.undo_enabled())

    def test_press_at_edges_end_is_no_change(self):
        self.app.polygons = [list(SQUARE)]
        self.drag((109, 101))
        self.assertEqual(self.app.history, [])

    def test_removals(self):
        self.app.polygons = [list(PENTAGON), list(TRIANGLE)]
        self.app.points = [(600, 300), (660, 300), (660, 360)]
        self.app.remove_vertex(0, 1)
        self.app.remove_polygon(1)
        self.app.remove_point(1)
        self.app.remove_points()
        self.assertEqual((self.app.polygons, self.app.points), ([SQUARE], []))
        self.app.undo()
        self.assertEqual(self.app.points, [(600, 300), (660, 360)])
        self.app.undo()
        self.assertEqual(self.app.points, [(600, 300), (660, 300), (660, 360)])
        self.app.undo()
        self.assertEqual(self.app.polygons, [SQUARE, TRIANGLE])
        self.app.undo()
        self.assertEqual(self.app.polygons, [PENTAGON, TRIANGLE])
        self.assertFalse(self.undo_enabled())

    def test_clear(self):
        self.app.clear()  # nothing to clear
        self.assertEqual(self.app.history, [])
        self.draw(TRIANGLE)
        self.click(600, 300)
        self.app.clear()
        self.app.undo()
        self.assertEqual(self.app.polygons, [TRIANGLE])
        self.assertEqual(self.app.points, [(600, 300)])

    def test_undone_scene_is_a_copy(self):
        # Changing the scene again mustn't change what's left to undo to.
        self.app.polygons = [list(SQUARE)]
        self.app.remove_vertex(0, 0)
        self.drag((101, 101))  # not a vertex any more, so draws a point
        self.drag((201, 201), (241, 241))
        self.app.undo()
        self.app.undo()
        self.app.undo()
        self.assertEqual(self.app.polygons, [SQUARE])
        self.assertEqual(self.app.points, [])

    def test_ignored_while_dragging(self):
        self.app.polygons = [list(SQUARE)]
        self.app.remove_vertex(0, 0)
        self.app.on_press(event(201, 101))
        self.app.on_drag(event(241, 81))
        self.app.undo()
        self.app.on_drag(event(261, 81))
        self.app.on_release(event(261, 81))
        self.assertEqual(self.app.polygons, [[(260, 80)] + SQUARE[2:]])
        self.app.undo()
        self.app.undo()
        self.assertEqual(self.app.polygons, [SQUARE])

    def test_shown_skeleton_follows_undo(self):
        self.app.polygons = [list(PENTAGON)]
        self.app.compute_skeleton()
        self.app.remove_vertex(0, 1)
        self.assertFalse(any((140, 60) in arc
                             for arc in self.app.skeleton_edges))
        self.app.undo()
        self.assertTrue(self.app.show_skeleton)
        self.assertTrue(any((140, 60) in arc
                            for arc in self.app.skeleton_edges))

    def test_undoing_only_polygon_takes_skeleton_away(self):
        self.draw(TRIANGLE)
        self.app.compute_skeleton()
        self.app.undo()
        self.assertEqual(self.app.points, TRIANGLE)
        self.assertEqual(self.app.skeleton_edges, [])
        self.assertFalse(self.app.show_skeleton)


class RedoTest(EditTest):
    def test_button(self):
        self.assertEqual(self.app.redo_button.cget("text"), "Redo")
        self.assertFalse(self.redo_enabled())
        self.click(300, 300)
        self.assertFalse(self.redo_enabled())
        self.app.undo()
        self.assertTrue(self.redo_enabled())
        self.app.redo()
        self.assertFalse(self.redo_enabled())
        self.assertTrue(self.undo_enabled())
        self.assertEqual(self.app.points, [(300, 300)])

    def test_keys(self):
        for key in ("<Control-Key-y>", "<Control-Key-Z>"):
            self.assertIn(key, self.root.bind())

    def test_nothing_to_redo(self):
        self.click(300, 300)
        self.app.redo()
        self.assertEqual(self.app.points, [(300, 300)])

    def test_redoes_in_order(self):
        self.draw(TRIANGLE)  # three points, and closing
        for _ in range(3):
            self.app.undo()
        self.assertEqual(self.state(), ([], TRIANGLE[:1]))
        self.app.redo()
        self.assertEqual(self.app.points, TRIANGLE[:2])
        self.app.redo()
        self.assertEqual(self.state(), ([], TRIANGLE))
        self.assertEqual(self.app.status.cget("text"), "Redid adding a point.")
        self.app.redo()
        self.assertEqual(self.state(), ([TRIANGLE], []))
        self.assertEqual(self.app.status.cget("text"),
                         "Redid closing polygon #1.")
        self.assertFalse(self.redo_enabled())

    def test_redo_drag_and_removals(self):
        self.app.polygons = [list(SQUARE), list(TRIANGLE)]
        self.drag((141, 102), (143, 61))  # adds a vertex: the pentagon
        self.app.remove_polygon(1)
        self.app.remove_vertex(0, 0)
        steps = [([SQUARE, TRIANGLE], []), ([PENTAGON, TRIANGLE], []),
                 ([PENTAGON], []), ([PENTAGON[1:]], [])]
        for scene in reversed(steps[:-1]):
            self.app.undo()
            self.assertEqual(self.state(), scene)
        for scene in steps[1:]:
            self.app.redo()
            self.assertEqual(self.state(), scene)

    def test_new_change_drops_redo(self):
        self.click(300, 300)
        self.click(360, 300)
        self.app.undo()
        self.click(300, 360)
        self.assertFalse(self.redo_enabled())
        self.app.redo()
        self.assertEqual(self.app.points, [(300, 300), (300, 360)])

    def test_no_change_keeps_redo(self):
        self.app.polygons = [list(SQUARE)]
        self.app.remove_vertex(0, 1)
        self.app.undo()
        self.drag((101, 101))  # a click on a vertex
        self.drag((109, 101))  # a press at an edge's end
        self.app.clear()
        self.app.undo()  # the clear
        self.assertTrue(self.redo_enabled())
        self.app.redo()  # the clear
        self.app.redo()
        self.assertEqual(self.app.polygons, [])
        self.app.undo()
        self.app.undo()
        self.assertEqual(self.app.polygons, [SQUARE])

    def test_back_and_forth_keeps_copies(self):
        self.app.polygons = [list(SQUARE)]
        self.drag((101, 101), (61, 61))
        for _ in range(3):
            self.app.undo()
            self.assertEqual(self.app.polygons, [SQUARE])
            self.app.redo()
            self.assertEqual(self.app.polygons, [[(60, 60)] + SQUARE[1:]])
        # Dragging the redone scene mustn't change the one to undo to.
        self.drag((61, 61), (21, 21))
        self.app.undo()
        self.app.undo()
        self.assertEqual(self.app.polygons, [SQUARE])

    def test_ignored_while_dragging(self):
        self.app.polygons = [list(SQUARE)]
        self.app.remove_vertex(0, 0)
        self.app.undo()
        self.app.on_press(event(201, 101))
        self.app.on_drag(event(241, 81))
        self.app.redo()
        self.app.on_release(event(241, 81))
        self.assertEqual(self.app.polygons,
                         [[(100, 100), (240, 80)] + SQUARE[2:]])
        self.assertFalse(self.redo_enabled())

    def test_shown_skeleton_follows_redo(self):
        self.app.polygons = [list(PENTAGON)]
        self.app.compute_skeleton()
        self.app.remove_vertex(0, 1)
        self.app.undo()
        self.app.redo()
        self.assertTrue(self.app.show_skeleton)
        self.assertFalse(any((140, 60) in arc
                             for arc in self.app.skeleton_edges))
        self.assertTrue(any((100, 100) in arc
                            for arc in self.app.skeleton_edges))


if __name__ == "__main__":
    unittest.main()
