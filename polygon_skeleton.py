"""
Draw a closed polygon and compute its straight skeleton.

Dependencies:
    pip install shapely-polyskel
"""

import tkinter as tk
from tkinter import ttk, messagebox

from shapely_polyskel import skeletonize

GRID_SIZE = 20
CLOSE_RADIUS = 12
POINT_RADIUS = 4


class PolygonApp:
    def __init__(self, root):
        self.root = root
        root.title("Polygon Straight Skeleton")

        toolbar = ttk.Frame(root)
        toolbar.pack(side=tk.TOP, fill=tk.X)

        self.snap_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            toolbar,
            text="Snap to grid",
            variable=self.snap_var,
            command=self.redraw,
        ).pack(side=tk.LEFT, padx=4, pady=4)

        ttk.Button(toolbar, text="Compute skeleton",
                   command=self.compute_skeleton).pack(side=tk.LEFT, padx=4, pady=4)
        ttk.Button(toolbar, text="Undo point",
                   command=self.undo).pack(side=tk.LEFT, padx=4, pady=4)
        ttk.Button(toolbar, text="Clear",
                   command=self.clear).pack(side=tk.LEFT, padx=4, pady=4)

        self.status = ttk.Label(
            toolbar,
            text="Click to add points. Click near the first point (red) to close.",
        )
        self.status.pack(side=tk.LEFT, padx=10)

        self.canvas = tk.Canvas(root, bg="white", width=900, height=650,
                                highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.canvas.bind("<Motion>", self.on_motion)
        self.canvas.bind("<Leave>", self.on_leave)
        self.canvas.bind("<Configure>", lambda e: self.redraw())

        self.points = []
        self.closed = False
        self.skeleton_edges = []
        self.hover = None
        self.drag_index = None
        self.drag_moved = False

    # --- input handling ---------------------------------------------------

    def snap(self, x, y):
        if self.snap_var.get():
            return (round(x / GRID_SIZE) * GRID_SIZE,
                    round(y / GRID_SIZE) * GRID_SIZE)
        return (x, y)

    def find_vertex(self, x, y):
        r2 = (POINT_RADIUS + 4) ** 2
        for i, (px, py) in enumerate(self.points):
            if (x - px) ** 2 + (y - py) ** 2 <= r2:
                return i
        return None

    def on_press(self, event):
        if self.closed:
            idx = self.find_vertex(event.x, event.y)
            if idx is not None:
                self.drag_index = idx
                self.drag_moved = False
                return
            self.points = []
            self.closed = False
            self.skeleton_edges = []

        x, y = self.snap(event.x, event.y)

        if len(self.points) >= 3:
            x0, y0 = self.points[0]
            if (x - x0) ** 2 + (y - y0) ** 2 <= CLOSE_RADIUS ** 2:
                self.closed = True
                self.set_status(
                    f"Polygon closed with {len(self.points)} vertices. "
                    "Drag a vertex to reshape."
                )
                self.redraw()
                return

        if self.points and (x, y) == self.points[-1]:
            return

        self.points.append((x, y))
        self.set_status(f"{len(self.points)} point(s).")
        self.redraw()

    def on_drag(self, event):
        if self.drag_index is None:
            return
        new_pos = self.snap(event.x, event.y)
        if self.points[self.drag_index] == new_pos:
            return
        self.points[self.drag_index] = new_pos
        self.drag_moved = True
        self.redraw()

    def on_release(self, _event):
        if self.drag_index is None:
            return
        self.drag_index = None
        if self.drag_moved and self.skeleton_edges:
            self.compute_skeleton(silent=True)

    def on_motion(self, event):
        if self.closed:
            if self.hover is not None:
                self.hover = None
                self.redraw()
            idx = self.find_vertex(event.x, event.y) if self.points else None
            self.canvas.configure(cursor="hand2" if idx is not None else "")
            return
        if not self.points:
            return
        new_hover = self.snap(event.x, event.y)
        if self.hover != new_hover:
            self.hover = new_hover
            self.redraw()

    def on_leave(self, _event):
        self.canvas.configure(cursor="")
        if self.hover is not None:
            self.hover = None
            self.redraw()

    def undo(self):
        if self.closed:
            self.closed = False
            self.skeleton_edges = []
        elif self.points:
            self.points.pop()
        self.redraw()

    def clear(self):
        self.points = []
        self.closed = False
        self.skeleton_edges = []
        self.set_status("Cleared.")
        self.redraw()

    def set_status(self, text):
        self.status.configure(text=text)

    # --- drawing ----------------------------------------------------------

    def redraw(self):
        self.canvas.delete("all")
        self.draw_grid()
        self.draw_polygon()
        self.draw_skeleton()
        self.draw_points()

    def draw_grid(self):
        if not self.snap_var.get():
            return
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        for x in range(0, w, GRID_SIZE):
            self.canvas.create_line(x, 0, x, h, fill="#eee")
        for y in range(0, h, GRID_SIZE):
            self.canvas.create_line(0, y, w, y, fill="#eee")

    def draw_polygon(self):
        for i in range(len(self.points) - 1):
            x1, y1 = self.points[i]
            x2, y2 = self.points[i + 1]
            self.canvas.create_line(x1, y1, x2, y2, fill="black", width=2)
        if self.closed and len(self.points) >= 3:
            x1, y1 = self.points[-1]
            x2, y2 = self.points[0]
            self.canvas.create_line(x1, y1, x2, y2, fill="black", width=2)
        elif self.points and self.hover and not self.closed:
            x1, y1 = self.points[-1]
            x2, y2 = self.hover
            self.canvas.create_line(x1, y1, x2, y2, fill="#888", dash=(3, 3))

    def draw_points(self):
        for i, (x, y) in enumerate(self.points):
            highlight = (i == 0 and len(self.points) >= 3 and not self.closed)
            color = "red" if highlight else "#1e6fd9"
            r = POINT_RADIUS
            self.canvas.create_oval(x - r, y - r, x + r, y + r,
                                    fill=color, outline="")

    def draw_skeleton(self):
        for (x1, y1), (x2, y2) in self.skeleton_edges:
            self.canvas.create_line(x1, y1, x2, y2,
                                    fill="#d23", width=2)

    # --- straight skeleton ------------------------------------------------

    def compute_skeleton(self, silent=False):
        if not self.closed or len(self.points) < 3:
            if not silent:
                messagebox.showinfo(
                    "Polygon not closed",
                    "Add at least three points and click near the first point "
                    "(highlighted red) to close the polygon."
                )
            return
        # shapely-polyskel treats the y-axis as going downwards (same as
        # Tkinter), so coordinates are passed through directly. It expects the
        # outer boundary in CCW order *with that y-down convention*, which is a
        # negative signed area when computed with the standard math formula.
        pts = list(self.points)
        if signed_area(pts) > 0:
            pts = pts[::-1]

        try:
            subtrees = skeletonize(polygon=pts)
        except Exception as e:
            self.skeleton_edges = []
            if silent:
                self.set_status(f"Skeleton error: {e}")
                self.redraw()
            else:
                messagebox.showerror("Skeleton error",
                                     f"Could not compute the skeleton:\n{e}")
            return

        edges = []
        for sub in subtrees:
            sx, sy = sub.source.x, sub.source.y
            for sink in sub.sinks:
                edges.append(((sx, sy), (sink.x, sink.y)))
        self.skeleton_edges = edges
        self.set_status(f"Straight skeleton: {len(edges)} edges.")
        self.redraw()


def signed_area(poly):
    n = len(poly)
    s = 0.0
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return s / 2.0


if __name__ == "__main__":
    root = tk.Tk()
    PolygonApp(root)
    root.mainloop()
