"""
Tests for the Show menu: its sections for the two methods, computing the
mode picked right away, and going back to showing only the polygons.

Run with: python -m unittest
The tests need a display, and are skipped without one.
"""

import tkinter as tk
import unittest

from .app import (CORRIDORS, DISK_MODES, DISK_PACKING, FOLD_AND_CUT, INSIDE,
                  POLYGONS_ONLY, SKELETON_MODES)
from .test_edit_vertices import PENTAGON, AppTest, event


class ShowMenuTest(AppTest):
    polygons = [PENTAGON]

    def entries(self):
        """The menu's entries, as (type, label, state) triples."""
        menu = self.app.mode_menu
        entries = []
        for i in range(menu.index(tk.END) + 1):
            kind = menu.type(i)
            if kind == "separator":
                entries.append((kind, None, None))
            else:
                entries.append((kind, menu.entrycget(i, "label"),
                                str(menu.entrycget(i, "state"))))
        return entries

    def test_sections_for_the_two_methods(self):
        self.assertEqual(
            self.entries(),
            [("radiobutton", POLYGONS_ONLY, tk.NORMAL),
             ("separator", None, None),
             ("command", "Straight skeleton method", tk.DISABLED)]
            + [("radiobutton", mode, tk.NORMAL) for mode in SKELETON_MODES]
            + [("separator", None, None),
               ("command", "Disk-packing method", tk.DISABLED)]
            + [("radiobutton", mode, tk.NORMAL) for mode in DISK_MODES])

    def test_starts_with_polygons_only(self):
        self.assertEqual(self.app.mode_var.get(), POLYGONS_ONLY)

    def test_no_compute_button(self):
        toolbar = self.app.mode_menu.master.master
        labels = [w.cget("text") for w in toolbar.winfo_children()
                  if w.winfo_class() == "TButton"]
        self.assertNotIn("Compute", labels)

    def test_picking_a_mode_computes_it(self):
        self.pick(INSIDE)
        self.assertEqual(self.app.mode_var.get(), INSIDE)
        self.assertNotEqual(self.app.skeleton_edges, [])
        self.assertEqual(self.app.perpendiculars, [])
        self.pick(FOLD_AND_CUT)
        self.assertNotEqual(self.app.perpendiculars, [])
        self.assertIn("Fold-and-cut creases", self.app.status.cget("text"))
        self.pick(CORRIDORS)
        self.assertNotEqual(self.app.corridors, [])

    def test_picking_a_disk_mode_computes_it(self):
        self.pick(DISK_PACKING)
        self.assertIsNotNone(self.app.disks)
        self.pick(INSIDE)
        self.assertIsNone(self.app.disks)

    def test_polygons_only_takes_away_creases(self):
        self.pick(FOLD_AND_CUT)
        self.pick(POLYGONS_ONLY)
        self.assertEqual(self.app.skeleton_edges, [])
        self.assertEqual(self.app.perpendiculars, [])
        self.assertEqual(self.app.polygons, [PENTAGON])
        self.assertIn("only the polygons", self.app.status.cget("text"))

    def test_polygons_only_takes_away_disks(self):
        self.pick(DISK_PACKING)
        self.pick(POLYGONS_ONLY)
        self.assertIsNone(self.app.disks)

    def test_polygons_only_computes_nothing_after_edits(self):
        self.pick(POLYGONS_ONLY)
        self.app.remove_vertex(0, 1)
        self.app.undo()
        self.assertEqual(self.app.skeleton_edges, [])

    def test_mode_picked_with_no_polygons_waits_for_one(self):
        self.app.polygons = []
        self.pick(INSIDE)
        self.assertEqual(self.app.skeleton_edges, [])
        for x, y in PENTAGON + PENTAGON[:1]:
            self.app.on_press(event(x, y))
            self.app.on_release(event(x, y))
        self.assertEqual(self.app.polygons, [PENTAGON])
        self.assertNotEqual(self.app.skeleton_edges, [])

    def test_clear_keeps_the_mode(self):
        self.pick(INSIDE)
        self.app.clear()
        self.assertEqual(self.app.skeleton_edges, [])
        self.assertEqual(self.app.mode_var.get(), INSIDE)


if __name__ == "__main__":
    unittest.main()
