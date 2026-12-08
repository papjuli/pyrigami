"""
Tests for saving the polygons and the grid to a file and opening them again,
in the file format and in the app.

Run with: python -m unittest
The tests driving the app need a display, and are skipped without one.
"""

import json
import os
import tempfile
import tkinter as tk
import unittest
from unittest import mock

from .app import (CANVAS_WIDTH, INSIDE, POLYGONS_ONLY, SQUARE_GRID,
                  TRIANGLE_GRID, VERTICAL_TRIANGLE_GRID, snap_to_grid)
from .polygon_file import (FORMAT, VERSION, PolygonFile, dumps, load, loads,
                           save)
from .test_edit_vertices import HOLE, OUTER, SQUARE, AppTest, event
from .test_fold_and_cut import SCENES

TRIANGLE = [(300, 300), (400, 300), (340, 380)]


class FileFormatTest(unittest.TestCase):
    def test_round_trip(self):
        polygons = [OUTER, HOLE, [(0.5, 1.25), (10, 0), (7.75, 3)]]
        self.assertEqual(loads(dumps(polygons)), PolygonFile(polygons, None))
        self.assertEqual(loads(dumps(polygons, VERTICAL_TRIANGLE_GRID)),
                         PolygonFile(polygons, VERTICAL_TRIANGLE_GRID))

    def test_round_trip_is_exact(self):
        # The triangle grid's points and the random polygons' have many
        # digits, which must all come back for points in line to stay so.
        for name in ("triangle grid in line", "star of David", "random 0",
                     "star"):
            with self.subTest(name):
                self.assertEqual(loads(dumps(SCENES[name])).polygons,
                                 SCENES[name])

    def test_points_are_tuples_in_lists(self):
        # As the app keeps them: it moves a polygon's points, and compares
        # them with snapped points.
        polygons = loads(dumps([SQUARE])).polygons
        self.assertIsInstance(polygons[0], list)
        self.assertIsInstance(polygons[0][0], tuple)

    def test_layout(self):
        self.assertEqual(
            dumps([SQUARE, TRIANGLE], VERTICAL_TRIANGLE_GRID),
            '{\n'
            '  "format": "pyrigami polygons",\n'
            '  "version": 1,\n'
            '  "grid": "triangle (vertical)",\n'
            '  "polygons": [\n'
            '    [[100, 100], [200, 100], [200, 200], [100, 200]],\n'
            '    [[300, 300], [400, 300], [340, 380]]\n'
            '  ]\n'
            '}\n')
        self.assertEqual(json.loads(dumps([]))["polygons"], [])
        # Without a grid, the file leaves it out.
        self.assertNotIn("grid", json.loads(dumps([SQUARE])))

    def test_hand_written_file(self):
        # Without the format, the version and the grid, with the first
        # point repeated at the end, and spread over lines.
        text = '{"polygons": [[[0, 0], [10, 0],\n [10, 10], [0, 0]]]}'
        self.assertEqual(loads(text),
                         PolygonFile([[(0, 0), (10, 0), (10, 10)]], None))

    def test_not_a_polygon_file(self):
        for text, message in [
                ("", "isn't JSON"),
                ("[[[0, 0], [1, 0], [0, 1]]]", 'no "polygons"'),
                ('{"format": "something else", "polygons": []}',
                 "'something else' file"),
                ('{"version": 2, "polygons": []}', "version 2, newer"),
                ('{"polygons": {}}', "list of polygons"),
                ('{"polygons": [3]}', "#1 should be a list of points"),
                ('{"polygons": [[[0, 0], [1, 0], [1, 1]], [[0, 0], [1, 0]]]}',
                 "#2 has fewer than three points"),
                ('{"polygons": [[[0, 0], [1, 0], [1, 1], [0, 0]]]}', None),
                ('{"polygons": [[[0, 0], [1, 0], [0, 0]]]}',
                 "fewer than three points"),
                ('{"polygons": [[[0, 0], [1, 0], [1, 1, 1]]]}',
                 "isn't two numbers: [1, 1, 1]"),
                ('{"polygons": [[[0, 0], [1, 0], ["1", 1]]]}',
                 "isn't two numbers"),
                ('{"polygons": [[[0, 0], [1, 0], [true, 1]]]}',
                 "isn't two numbers"),
                ('{"polygons": [[[0, 0], [1, 0], [NaN, 1]]]}',
                 "isn't two numbers"),
                ('{"grid": 3, "polygons": []}', "name of a grid, not 3"),
                ('{"grid": null, "polygons": []}', None),
                # Whether the app has the grid is up to the app.
                ('{"grid": "hexagon", "polygons": []}', None),
        ]:
            with self.subTest(text):
                if message is None:
                    loads(text)
                    continue
                with self.assertRaises(ValueError) as caught:
                    loads(text)
                self.assertIn(message, str(caught.exception))

    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "shape.json")
            save(path, [SQUARE], TRIANGLE_GRID)
            self.assertEqual(load(path), PolygonFile([SQUARE], TRIANGLE_GRID))
            with open(path, "rb") as f:
                data = json.load(f)
            self.assertEqual((data["format"], data["version"]),
                             (FORMAT, VERSION))
            with open(path, "wb") as f:
                f.write(b"\x89PNG\r\n\x1a\n\xff")
            with self.assertRaises(ValueError):
                load(path)
            with self.assertRaises(OSError):
                load(os.path.join(directory, "missing.json"))


class AppFileTest(AppTest):
    """Saving and opening polygon files from the app's File menu."""

    def setUp(self):
        super().setUp()
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = directory.name

    def path(self, name):
        return os.path.join(self.directory, name)

    def invoke(self, label):
        """Pick the File menu's entry with the label, as a click would."""
        menu = self.app.file_menu
        for i in range(menu.index(tk.END) + 1):
            if (menu.type(i) == "command"
                    and menu.entrycget(i, "label") == label):
                menu.invoke(i)
                return
        self.fail(f"no {label!r} in the File menu")

    def save_as(self, path):
        with mock.patch("src.app.filedialog.asksaveasfilename",
                        return_value=path) as dialog:
            self.invoke("Save polygons…")
        return dialog

    def open(self, path):
        with mock.patch("src.app.filedialog.askopenfilename",
                        return_value=path) as dialog:
            self.invoke("Open polygons…")
        return dialog

    def status(self):
        return self.app.status.cget("text")

    def test_file_menu(self):
        menu = self.app.file_menu
        entries = [(menu.type(i), menu.type(i) != "separator"
                    and menu.entrycget(i, "label"))
                   for i in range(menu.index(tk.END) + 1)]
        self.assertEqual(entries, [("command", "Open polygons…"),
                                   ("command", "Save polygons…"),
                                   ("separator", False),
                                   ("command", "Save as PDF/image…")])
        for key in ("<Control-Key-o>", "<Control-Key-S>", "<Control-Key-s>"):
            self.assertIn(key, self.root.bind())

    def test_toolbar_fits_the_canvas(self):
        self.root.update_idletasks()
        self.assertLessEqual(self.app.mode_menu.master.master.winfo_reqwidth(),
                             CANVAS_WIDTH)
        self.assertEqual(self.root.winfo_reqwidth(), CANVAS_WIDTH)

    def test_save_then_open(self):
        self.app.polygons = [list(OUTER), list(HOLE)]
        self.app.grid_var.set(TRIANGLE_GRID)
        self.save_as(self.path("shape.json"))
        self.assertEqual(self.status(),
                         f"Saved 2 polygon(s) to {self.path('shape.json')}.")
        self.app.clear()
        self.app.grid_var.set(SQUARE_GRID)
        self.open(self.path("shape.json"))
        self.assertEqual(self.app.polygons, [OUTER, HOLE])
        self.assertEqual(self.app.grid_var.get(), TRIANGLE_GRID)
        self.assertEqual(self.status(), f"Opened 2 polygon(s) from "
                                        f"{self.path('shape.json')}.")

    def test_adds_the_extension(self):
        self.save_as(self.path("shape"))
        self.assertEqual(load(self.path("shape.json")).polygons, [SQUARE])

    def test_dialogs_start_with_the_last_file(self):
        dialog = self.save_as(self.path("shape.json"))
        self.assertEqual(dialog.call_args.kwargs["initialfile"],
                         "polygons.json")
        dialog = self.open(self.path("shape.json"))
        self.assertEqual(dialog.call_args.kwargs["initialdir"],
                         self.directory)
        self.assertEqual(dialog.call_args.kwargs["initialfile"], "shape.json")

    def test_cancelling_changes_nothing(self):
        self.save_as("")
        self.assertEqual(os.listdir(self.directory), [])
        self.open("")
        self.assertEqual(self.app.polygons, [SQUARE])
        self.assertEqual(self.app.history, [])

    def test_nothing_to_save(self):
        self.app.polygons = []
        self.app.on_press(event(300, 300))  # a point, but no polygon
        dialog = self.save_as(self.path("shape.json"))
        dialog.assert_not_called()
        self.assertIn("no polygons to save", self.status())

    def test_saves_without_the_unfinished_polygon(self):
        self.app.on_press(event(300, 300))
        self.save_as(self.path("shape.json"))
        self.assertEqual(load(self.path("shape.json")).polygons, [SQUARE])
        self.assertIn("without the unfinished one", self.status())

    def test_open_replaces_the_scene_and_undo_takes_it_back(self):
        save(self.path("triangle.json"), [TRIANGLE])
        self.app.on_press(event(500, 500))  # a point of a new polygon
        self.open(self.path("triangle.json"))
        self.assertEqual((self.app.polygons, self.app.points), ([TRIANGLE], []))
        self.app.undo()
        self.assertEqual((self.app.polygons, self.app.points),
                         ([SQUARE], [(500, 500)]))
        self.assertEqual(self.status(), "Undid opening triangle.json.")
        self.app.redo()
        self.assertEqual(self.app.polygons, [TRIANGLE])

    def test_opened_polygons_can_be_edited(self):
        save(self.path("triangle.json"), [TRIANGLE])
        self.open(self.path("triangle.json"))
        # Drag the first vertex.
        self.app.on_press(event(300, 300))
        self.app.on_drag(event(281, 302))
        self.app.on_release(event(281, 302))
        self.assertEqual(self.app.polygons,
                         [[(280, 300), (400, 300), (340, 380)]])

    def test_open_computes_what_is_shown(self):
        self.pick(INSIDE)
        edges = self.app.skeleton_edges
        save(self.path("shape.json"), [OUTER, HOLE])
        self.open(self.path("shape.json"))
        self.assertNotEqual(self.app.skeleton_edges, [])
        self.assertNotEqual(self.app.skeleton_edges, edges)
        self.assertEqual(self.app.mode_var.get(), INSIDE)

    def test_bad_file_shows_an_error(self):
        with open(self.path("bad.json"), "w") as f:
            f.write('{"polygons": [[[0, 0], [1, 0]]]}')
        with mock.patch("src.app.messagebox.showerror") as showerror:
            self.open(self.path("bad.json"))
            self.open(self.path("missing.json"))
        self.assertEqual(showerror.call_count, 2)
        self.assertIn("fewer than three points",
                      showerror.call_args_list[0].args[1])
        self.assertEqual(self.app.polygons, [SQUARE])
        self.assertEqual(self.app.history, [])

    def test_unwritable_file_shows_an_error(self):
        with mock.patch("src.app.messagebox.showerror") as showerror:
            self.save_as(self.path(os.path.join("missing", "shape.json")))
        showerror.assert_called_once()

    def test_mode_stays_polygons_only(self):
        save(self.path("shape.json"), [OUTER, HOLE])
        self.open(self.path("shape.json"))
        self.assertEqual(self.app.mode_var.get(), POLYGONS_ONLY)
        self.assertEqual(self.app.skeleton_edges, [])

    def test_saves_the_grid(self):
        self.app.grid_var.set(TRIANGLE_GRID)
        self.save_as(self.path("shape.json"))
        self.assertEqual(load(self.path("shape.json")).grid, TRIANGLE_GRID)

    def test_open_switches_to_the_files_grid(self):
        save(self.path("shape.json"), [TRIANGLE], VERTICAL_TRIANGLE_GRID)
        self.open(self.path("shape.json"))
        self.assertEqual(self.app.grid_var.get(), VERTICAL_TRIANGLE_GRID)
        # New points snap to it, not to the square grid.
        self.app.on_press(event(503, 498))
        self.assertEqual(self.app.points,
                         [snap_to_grid(503, 498, VERTICAL_TRIANGLE_GRID)])
        self.assertNotEqual(self.app.points, [(500, 500)])

    def test_file_without_a_grid_keeps_the_grid(self):
        self.app.grid_var.set(TRIANGLE_GRID)
        save(self.path("shape.json"), [TRIANGLE])
        self.open(self.path("shape.json"))
        self.assertEqual(self.app.grid_var.get(), TRIANGLE_GRID)

    def test_unknown_grid_shows_an_error(self):
        save(self.path("shape.json"), [TRIANGLE], "hexagon")
        with mock.patch("src.app.messagebox.showerror") as showerror:
            self.open(self.path("shape.json"))
        self.assertIn("'hexagon' grid", showerror.call_args.args[1])
        self.assertEqual(self.app.polygons, [SQUARE])
        self.assertEqual(self.app.grid_var.get(), SQUARE_GRID)
        self.assertEqual(self.app.history, [])

    def test_undo_keeps_the_grid(self):
        # The grid isn't part of the scene: switching grids in the Grid box
        # isn't a change to undo either.
        save(self.path("shape.json"), [TRIANGLE], TRIANGLE_GRID)
        self.open(self.path("shape.json"))
        self.app.undo()
        self.assertEqual(self.app.polygons, [SQUARE])
        self.assertEqual(self.app.grid_var.get(), TRIANGLE_GRID)


if __name__ == "__main__":
    unittest.main()
