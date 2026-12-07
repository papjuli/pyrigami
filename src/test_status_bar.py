"""
Tests for the status bar, which wraps long messages instead of widening the
window.

Run with: python -m unittest
The tests need a display, and are skipped without one.
"""

import unittest

from .test_edit_vertices import AppTest

LONG_MESSAGE = "A message too long to fit on one line of the status bar. " * 3
VERY_LONG_MESSAGE = LONG_MESSAGE * 10


class StatusBarTest(AppTest):
    def window_size(self):
        """The size the window asks for, before any resizing by hand."""
        self.root.update_idletasks()
        return self.root.winfo_reqwidth(), self.root.winfo_reqheight()

    def test_long_message_keeps_window_size(self):
        size = self.window_size()
        for message in (LONG_MESSAGE, VERY_LONG_MESSAGE, "Short."):
            self.app.set_status(message)
            self.assertEqual(self.window_size(), size)

    def test_room_for_two_lines(self):
        self.app.set_status("One line.")
        one_line = self.window_size()
        self.app.set_status("Two\nlines.")
        self.assertEqual(self.window_size(), one_line)
        self.assertGreaterEqual(self.app.status.master.winfo_reqheight(),
                                self.app.status.winfo_reqheight())

    def test_wraps_to_its_width(self):
        # The window is hidden in the tests, so nothing lays the label out:
        # tell it its new width as laying it out would.
        self.app.set_status(LONG_MESSAGE)
        for width in (800, 500):
            self.app.status.event_generate("<Configure>", width=width)
            self.assertEqual(int(str(self.app.status.cget("wraplength"))),
                             width)


if __name__ == "__main__":
    unittest.main()
