"""
Tests for zooming with the scroll wheel and panning by dragging with it,
around the big paper, and for saving what the canvas shows.

Run with: python -m unittest
The tests driving the app need a display, and are skipped without one.
"""

import math
import random
import unittest
from types import SimpleNamespace
from unittest import mock

from .app import (CANVAS_HEIGHT, CANVAS_WIDTH, FOLD_AND_CUT, GRID_SIZE,
                  MAX_ZOOM_LEVEL, MIN_ZOOM_LEVEL, NO_GRID, PAPER_HEIGHT,
                  PAPER_WIDTH, POINT_RADIUS, SQUARE_GRID, TRIANGLE_GRID,
                  TRIANGLE_ROW_HEIGHT, View, grid_lines)
from .canvas_export import canvas_shapes
from .test_edit_vertices import SQUARE, AppTest, event


class ViewTest(unittest.TestCase):
    def assertPointsAlmostEqual(self, p, q):
        self.assertAlmostEqual(p[0], q[0], places=9)
        self.assertAlmostEqual(p[1], q[1], places=9)

    def test_default_shows_plane_as_is(self):
        self.assertEqual(View().zoom, 1)
        self.assertEqual(View().to_canvas(30, 40), (30, 40))
        self.assertEqual(View().to_plane(30, 40), (30, 40))

    def test_four_steps_double(self):
        self.assertEqual(View(4).zoom, 2)
        self.assertEqual(View(-8).zoom, 0.25)

    def test_to_plane_undoes_to_canvas(self):
        view = View(3, 10.5, -7)
        self.assertPointsAlmostEqual(view.to_plane(*view.to_canvas(30, 40)),
                                     (30, 40))

    def test_zoom_keeps_point_under_mouse(self):
        view = View(1, 30, 40)
        for steps in (3, -5):
            zoomed = view.zoomed(steps, 200, 150)
            self.assertEqual(zoomed.level, 1 + steps)
            self.assertPointsAlmostEqual(zoomed.to_plane(200, 150),
                                         view.to_plane(200, 150))

    def test_zoom_in_and_out_comes_back(self):
        view = View().zoomed(5, 123, 45).zoomed(-5, 123, 45)
        self.assertEqual(view.level, 0)
        self.assertAlmostEqual(view.dx, 0, places=9)
        self.assertAlmostEqual(view.dy, 0, places=9)

    def test_zoom_stops_at_limits(self):
        self.assertEqual(View().zoomed(100, 50, 50).level, MAX_ZOOM_LEVEL)
        self.assertEqual(View().zoomed(-100, 50, 50).level, MIN_ZOOM_LEVEL)
        top = View(MAX_ZOOM_LEVEL, 10, 20)
        self.assertEqual(top.zoomed(1, 50, 50), top)

    def test_pan_moves_plane_on_canvas(self):
        view = View(4, 10, 20).panned(5, -3)
        self.assertEqual(view, View(4, 15, 17))
        self.assertEqual(view.to_canvas(0, 0), (15, 17))


class GridLinesTest(unittest.TestCase):
    def test_square_grid_at_100(self):
        self.assertEqual(grid_lines(SQUARE_GRID, 0, 0, 100, 60),
                         [(0, 0, 0, 60), (20, 0, 20, 60), (40, 0, 40, 60),
                          (60, 0, 60, 60), (80, 0, 80, 60),
                          (0, 0, 100, 0), (0, 20, 100, 20), (0, 40, 100, 40)])

    def test_no_grid(self):
        self.assertEqual(grid_lines(NO_GRID, -50, -50, 100, 60), [])

    def check_lines_through_points(self, grid, points, slopes):
        """Check that over random boxes, each of the grid's points in the
        box is on one of the grid's lines going each way, given as the
        sideways run for each unit down, or None for horizontal lines."""
        rng = random.Random(0)
        for _ in range(200):
            x0, y0 = rng.uniform(-500, 500), rng.uniform(-500, 500)
            x1, y1 = x0 + rng.uniform(1, 400), y0 + rng.uniform(1, 400)
            lines = grid_lines(grid, x0, y0, x1, y1)
            for px, py in points:
                if not (x0 <= px < x1 and y0 <= py < y1):
                    continue
                for slope in slopes:
                    self.assertTrue(
                        any(on_line(px, py, line, slope) for line in lines),
                        f"{(px, py)} on no line of slope {slope} in "
                        f"{(x0, y0, x1, y1)}")

    def test_square_grid_lines_through_points_in_box(self):
        points = [(GRID_SIZE * col, GRID_SIZE * row)
                  for row in range(-30, 50) for col in range(-30, 50)]
        self.check_lines_through_points(SQUARE_GRID, points, [None, 0])

    def test_triangle_grid_lines_through_points_in_box(self):
        points = [(GRID_SIZE * (col + row % 2 / 2), TRIANGLE_ROW_HEIGHT * row)
                  for row in range(-30, 60) for col in range(-30, 50)]
        run = 1 / math.sqrt(3)
        self.check_lines_through_points(TRIANGLE_GRID, points,
                                        [None, run, -run])


def on_line(x, y, line, slope):
    """Whether (x, y) is on the line (x1, y1, x2, y2), whose sideways run
    for each unit down is slope, or None if it's horizontal."""
    x1, y1, x2, y2 = line
    if slope is None:
        return y1 == y2 == y and min(x1, x2) <= x <= max(x1, x2)
    if y2 == y1 or not math.isclose((x2 - x1) / (y2 - y1), slope,
                                    abs_tol=1e-9):
        return False
    return (min(y1, y2) <= y <= max(y1, y2)
            and math.isclose(x1 + (y - y1) * slope, x, abs_tol=1e-6))


def wheel(x, y, delta):
    return SimpleNamespace(x=x, y=y, delta=delta)


class ZoomAppTest(AppTest):
    polygons = [SQUARE]

    def test_press_adds_point_under_mouse(self):
        self.app.view = View(4, 10, 20)  # at 200%
        self.app.on_press(event(2 * 140 + 10, 2 * 300 + 20))
        self.assertEqual(self.app.points, [(140, 300)])

    def test_drag_moves_vertex_to_point_under_mouse(self):
        self.app.view = View(-4, 10, 20)  # at 50%
        self.app.on_press(event(60, 70))  # at the vertex (100, 100)
        self.app.on_drag(event(51, 61))
        self.app.on_release(event(51, 61))
        self.assertEqual(self.app.polygons[0][0], (80, 80))

    def test_grab_radius_is_in_pixels(self):
        # 8 * sqrt(2) from the vertex (100, 100): too far at 100%, but at
        # 50% only 5.7 pixels away.
        self.assertIsNone(self.app.find_vertex(92, 92))
        self.app.view = View(-4)
        self.assertEqual(self.app.find_vertex(92, 92), (0, 0))
        # 4 * sqrt(2) from it: near enough at 100%, but at 200% 11.3 pixels
        # away.
        self.app.view = View()
        self.assertEqual(self.app.find_vertex(96, 96), (0, 0))
        self.app.view = View(4)
        self.assertIsNone(self.app.find_vertex(96, 96))

    def test_wheel_zooms_around_mouse(self):
        before = self.app.view.to_plane(300, 200)
        self.app.on_wheel(wheel(300, 200, self.app.wheel_step))
        self.assertEqual(self.app.view.level, 1)
        after = self.app.view.to_plane(300, 200)
        self.assertAlmostEqual(after[0], before[0], places=9)
        self.assertAlmostEqual(after[1], before[1], places=9)
        self.app.on_wheel(wheel(300, 200, -2 * self.app.wheel_step))
        self.assertEqual(self.app.view.level, -1)

    def test_smooth_scrolling_zooms_a_step_at_a_time(self):
        for _ in range(3):
            self.app.on_wheel(wheel(300, 200, self.app.wheel_step / 4))
        self.assertEqual(self.app.view.level, 0)
        self.app.on_wheel(wheel(300, 200, self.app.wheel_step / 4))
        self.assertEqual(self.app.view.level, 1)

    def test_wheel_buttons_zoom(self):
        # How Tk 8.6 on X11 sends the wheel's steps.
        bindings = self.app.canvas.bind()
        self.assertIn("<Button-4>", bindings)
        self.assertIn("<Button-5>", bindings)
        self.app.zoom(1, event(300, 200))
        self.assertEqual(self.app.view.level, 1)
        self.app.zoom(-1, event(300, 200))
        self.assertEqual(self.app.view.level, 0)

    def test_zoom_label(self):
        self.assertEqual(self.app.zoom_label.cget("text"), "100%")
        self.app.zoom(4, event(300, 200))
        self.assertEqual(self.app.zoom_label.cget("text"), "200%")
        self.app.zoom(-6, event(300, 200))
        self.assertEqual(self.app.zoom_label.cget("text"), "71%")

    def test_drag_with_wheel_pans(self):
        self.app.view = View(4)
        self.app.on_pan_start(event(10, 10))
        self.app.on_pan(event(25, 0))
        self.app.on_pan(event(40, 50))
        self.app.on_pan_end(event(40, 50))
        self.assertEqual(self.app.view, View(4, 30, 40))
        self.app.on_pan(event(100, 100))  # a stray motion event
        self.assertEqual(self.app.view, View(4, 30, 40))

    def test_reset_view_puts_middle_of_paper_in_middle(self):
        self.app.view = View(5, 30, 40)
        self.app.reset_view()
        width, height = self.app.canvas_size()
        self.assertEqual(self.app.view.level, 0)
        self.assertEqual(
            self.app.view.to_canvas(PAPER_WIDTH / 2, PAPER_HEIGHT / 2),
            (width / 2, height / 2))
        self.assertEqual(self.app.zoom_label.cget("text"), "100%")

    def test_zoomed_all_the_way_out_shows_only_paper(self):
        # From the view the app starts with, on the canvas's starting size.
        view = self.app.home_view(CANVAS_WIDTH, CANVAS_HEIGHT).zoomed(
            MIN_ZOOM_LEVEL, CANVAS_WIDTH / 2, CANVAS_HEIGHT / 2)
        self.assertEqual(view.level, MIN_ZOOM_LEVEL)
        self.assertEqual(view.to_plane(0, 0), (0, 0))
        self.assertEqual(view.to_plane(CANVAS_WIDTH, CANVAS_HEIGHT),
                         (PAPER_WIDTH, PAPER_HEIGHT))

    def test_creases_on_the_whole_paper(self):
        # The perpendiculars run to the paper's edges, far off the canvas.
        self.app.mode_var.set(FOLD_AND_CUT)
        self.app.compute_skeleton()
        points = [p for polyline, _ in self.app.perpendiculars
                  for p in polyline]
        self.assertEqual(max(x for x, _ in points), PAPER_WIDTH)
        self.assertEqual(max(y for _, y in points), PAPER_HEIGHT)

    def test_resizing_paper_recomputes_creases_shown(self):
        self.app.mode_var.set(FOLD_AND_CUT)
        self.app.compute_skeleton()
        view = self.app.view
        self.app.resize_paper(500, 400)
        self.assertEqual(self.app.paper_size, (500, 400))
        self.assertEqual(self.app.view, view)
        points = [p for polyline, _ in self.app.perpendiculars
                  for p in polyline]
        self.assertEqual(max(x for x, _ in points), 500)
        self.assertEqual(max(y for _, y in points), 400)

    def test_points_without_grid_rounded_to_pixels(self):
        self.app.grid_var.set(NO_GRID)
        self.app.view = View(0, 0.3, 0.6)
        self.assertEqual(self.app.snap(*self.app.view.to_plane(300, 300)),
                         (300, 299))
        self.app.view = View(4)  # at 200%, to half units
        self.assertEqual(self.app.snap(*self.app.view.to_plane(301, 302)),
                         (150.5, 151))
        self.app.view = View(5)  # at 238%, to quarter units
        x, y = self.app.snap(123.4567, 89.0123)
        self.assertEqual((x, y), (123.5, 89))

    def test_drawing_zoomed_but_points_keep_their_size(self):
        self.app.view = View(4, 10, 20)
        self.app.redraw()
        canvas = self.app.canvas
        lines = [canvas.coords(item) for item in canvas.find_all()
                 if canvas.type(item) == "line"
                 and canvas.itemcget(item, "fill") == "black"]
        self.assertIn([210, 220, 410, 220], lines)
        ovals = [canvas.coords(item) for item in canvas.find_all()
                 if canvas.type(item) == "oval"]
        r = POINT_RADIUS
        self.assertIn([210 - r, 220 - r, 210 + r, 220 + r], ovals)

    def test_grey_off_paper_only_when_some_shows(self):
        self.app.view = View(MIN_ZOOM_LEVEL)  # still all paper
        self.app.redraw()
        self.assertEqual(self.app.canvas.find_withtag("view"), ())
        self.app.view = View(0, 10, 10)  # the paper's corner 10 pixels in
        self.app.redraw()
        self.assertNotEqual(self.app.canvas.find_withtag("view"), ())

    def test_saves_what_the_canvas_shows(self):
        saved = []

        def save(canvas, _path, skip_tags=()):
            saved.append(canvas_shapes(canvas, skip_tags))

        # At 200%, with the canvas off the paper's top, and a polygon
        # being drawn, with a line to the mouse.
        self.app.view = View(4, -50, 30)
        self.app.points = [(300, 300)]
        self.app.hover = (320, 300)
        self.app.redraw()
        canvas = self.app.canvas
        self.assertNotEqual(canvas.find_withtag("view"), ())
        self.assertNotEqual(canvas.find_withtag("hover"), ())
        with mock.patch("src.app.filedialog.asksaveasfilename",
                        return_value="drawing.pdf"), \
                mock.patch("src.canvas_export.save", save):
            self.app.save()
        # The square as the canvas shows it, without the grey off the paper.
        fills = [shape.points for shape in saved[0]
                 if shape.kind == "polygon" and shape.fill is not None
                 and shape.fill != (255, 255, 255)]
        self.assertEqual(fills, [[(150, 230), (350, 230), (350, 430),
                                  (150, 430)]])
        # Nor the line to the mouse.
        self.assertFalse(any(shape.dash for shape in saved[0]))
        self.assertEqual(self.app.status.cget("text"), "Saved drawing.pdf")

if __name__ == "__main__":
    unittest.main()
