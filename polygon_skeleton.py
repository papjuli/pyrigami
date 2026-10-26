"""
Draw closed polygons and compute their straight skeleton.

Polygons are combined with the even-odd rule: a polygon drawn inside another
one becomes a hole, a polygon drawn inside a hole becomes an island, and
polygons drawn side by side are separate parts.

Dependencies:
    pip install shapely-polyskel
"""

import tkinter as tk
from itertools import combinations
from tkinter import ttk, messagebox

from shapely import LinearRing
from shapely_polyskel import skeletonize

GRID_SIZE = 20
CLOSE_RADIUS = 12
POINT_RADIUS = 4
FILL_COLOR = "#e3ecf9"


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

        self.polygons = []
        self.points = []
        self.skeleton_edges = []
        self.show_skeleton = False
        self.hover = None
        self.drag_target = None
        self.drag_moved = False

    # --- input handling ---------------------------------------------------

    def snap(self, x, y):
        if self.snap_var.get():
            return (round(x / GRID_SIZE) * GRID_SIZE,
                    round(y / GRID_SIZE) * GRID_SIZE)
        return (x, y)

    def find_vertex(self, x, y):
        """Return (poly_idx, vert_idx) of a closed-polygon vertex near (x, y), or None."""
        r2 = (POINT_RADIUS + 4) ** 2
        for pi, poly in enumerate(self.polygons):
            for vi, (px, py) in enumerate(poly):
                if (x - px) ** 2 + (y - py) ** 2 <= r2:
                    return (pi, vi)
        return None

    def on_press(self, event):
        target = self.find_vertex(event.x, event.y)
        if target is not None:
            self.drag_target = target
            self.drag_moved = False
            return

        x, y = self.snap(event.x, event.y)

        if len(self.points) >= 3:
            x0, y0 = self.points[0]
            if (x - x0) ** 2 + (y - y0) ** 2 <= CLOSE_RADIUS ** 2:
                self.polygons.append(list(self.points))
                self.points = []
                self.hover = None
                self.set_status(
                    f"Closed polygon #{len(self.polygons)}. "
                    "Click to start another, or drag a vertex to reshape."
                )
                # The new polygon may be a hole that changes an existing
                # skeleton, so keep a displayed skeleton up to date.
                if self.show_skeleton:
                    self.compute_skeleton(silent=True)
                else:
                    self.redraw()
                return

        if self.points and (x, y) == self.points[-1]:
            return

        self.points.append((x, y))
        self.set_status(
            f"{len(self.points)} point(s) in current polygon."
        )
        self.redraw()

    def on_drag(self, event):
        if self.drag_target is None:
            return
        new_pos = self.snap(event.x, event.y)
        pi, vi = self.drag_target
        if self.polygons[pi][vi] == new_pos:
            return
        self.polygons[pi][vi] = new_pos
        self.drag_moved = True
        self.redraw()

    def on_release(self, _event):
        if self.drag_target is None:
            return
        self.drag_target = None
        if self.drag_moved and self.show_skeleton:
            self.compute_skeleton(silent=True)

    def on_motion(self, event):
        target = self.find_vertex(event.x, event.y)
        self.canvas.configure(cursor="hand2" if target is not None else "")

        if not self.points:
            if self.hover is not None:
                self.hover = None
                self.redraw()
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
        if self.points:
            self.points.pop()
        elif self.polygons:
            self.points = self.polygons.pop()
            self.skeleton_edges = []
            self.show_skeleton = False
            self.set_status(
                f"Reopened last polygon ({len(self.points)} vertices)."
            )
        self.redraw()

    def clear(self):
        self.polygons = []
        self.points = []
        self.skeleton_edges = []
        self.show_skeleton = False
        self.set_status("Cleared.")
        self.redraw()

    def set_status(self, text):
        self.status.configure(text=text)

    # --- drawing ----------------------------------------------------------

    def redraw(self):
        self.canvas.delete("all")
        self.draw_fill()
        self.draw_grid()
        self.draw_polygon()
        self.draw_skeleton()
        self.draw_points()

    def draw_fill(self):
        # Paint polygons from the outermost inwards, alternating between the
        # fill and the background colour, so holes and islands show up as such.
        depths = nesting_depths(self.polygons)
        for depth, poly in sorted(zip(depths, self.polygons), key=lambda t: t[0]):
            fill = FILL_COLOR if depth % 2 == 0 else "white"
            self.canvas.create_polygon(poly, fill=fill, outline="")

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
        for poly in self.polygons:
            n = len(poly)
            for i in range(n):
                x1, y1 = poly[i]
                x2, y2 = poly[(i + 1) % n]
                self.canvas.create_line(x1, y1, x2, y2, fill="black", width=2)
        for i in range(len(self.points) - 1):
            x1, y1 = self.points[i]
            x2, y2 = self.points[i + 1]
            self.canvas.create_line(x1, y1, x2, y2, fill="black", width=2)
        if self.points and self.hover:
            x1, y1 = self.points[-1]
            x2, y2 = self.hover
            self.canvas.create_line(x1, y1, x2, y2, fill="#888", dash=(3, 3))

    def draw_points(self):
        r = POINT_RADIUS
        for poly in self.polygons:
            for x, y in poly:
                self.canvas.create_oval(x - r, y - r, x + r, y + r,
                                        fill="#1e6fd9", outline="")
        for i, (x, y) in enumerate(self.points):
            highlight = (i == 0 and len(self.points) >= 3)
            color = "red" if highlight else "#1e6fd9"
            self.canvas.create_oval(x - r, y - r, x + r, y + r,
                                    fill=color, outline="")

    def draw_skeleton(self):
        for (x1, y1), (x2, y2) in self.skeleton_edges:
            self.canvas.create_line(x1, y1, x2, y2,
                                    fill="#d23", width=2)

    # --- straight skeleton ------------------------------------------------

    def compute_skeleton(self, silent=False):
        if not self.polygons:
            if not silent:
                messagebox.showinfo(
                    "No polygon",
                    "Add at least three points and click near the first point "
                    "(highlighted red) to close a polygon."
                )
            return
        self.show_skeleton = True

        problem = find_polygon_problem(self.polygons)
        if problem:
            self.skeleton_edges = []
            if silent:
                self.set_status(f"Can't compute skeleton: {problem}")
            else:
                messagebox.showerror("Invalid polygons", problem)
            self.redraw()
            return

        # shapely-polyskel treats the y-axis as going downwards (same as
        # Tkinter), so coordinates are passed through directly. It expects the
        # outer boundary in CCW order *with that y-down convention*, which is a
        # negative signed area when computed with the standard math formula,
        # and holes in CW order (positive signed area).
        edges = []
        errors = []
        for i, hole_indices in group_holes(self.polygons):
            pts = list(self.polygons[i])
            if signed_area(pts) > 0:
                pts = pts[::-1]
            holes = [self.polygons[j] for j in hole_indices]
            holes = [h if signed_area(h) > 0 else h[::-1] for h in holes]
            try:
                subtrees = skeletonize(polygon=pts, holes=holes)
            except Exception as e:
                errors.append((i + 1, e))
                continue
            for sub in subtrees:
                sx, sy = sub.source.x, sub.source.y
                for sink in sub.sinks:
                    edges.append(((sx, sy), (sink.x, sink.y)))

        self.skeleton_edges = edges
        if errors:
            msg = "; ".join(f"polygon #{i}: {e}" for i, e in errors)
            if silent:
                self.set_status(f"Skeleton error: {msg}")
            else:
                messagebox.showerror("Skeleton error",
                                     f"Could not compute the skeleton:\n{msg}")
        else:
            self.set_status(
                f"Straight skeleton: {len(edges)} edges across "
                f"{len(self.polygons)} polygon(s)."
            )
        self.redraw()


def signed_area(poly):
    n = len(poly)
    s = 0.0
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return s / 2.0


def point_in_polygon(point, poly):
    x, y = point
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def nesting_depths(polygons):
    """For each polygon, the number of other polygons that enclose it.

    Assumes the polygons don't touch or cross, so testing one vertex suffices.
    """
    return [sum(point_in_polygon(poly[0], other)
                for j, other in enumerate(polygons) if j != i)
            for i, poly in enumerate(polygons)]


def group_holes(polygons):
    """Pair each outer polygon with its holes, using the even-odd rule.

    Returns (outer_index, hole_indices) tuples. Polygons at an even nesting
    depth are outer boundaries; each polygon at an odd depth is a hole of the
    outer polygon directly enclosing it.
    """
    depths = nesting_depths(polygons)
    groups = []
    for i, (outer, depth) in enumerate(zip(polygons, depths)):
        if depth % 2 == 0:
            holes = [j for j, (poly, d) in enumerate(zip(polygons, depths))
                     if d == depth + 1 and point_in_polygon(poly[0], outer)]
            groups.append((i, holes))
    return groups


def find_polygon_problem(polygons):
    """Describe why the polygons can't be skeletonized, or return None."""
    for i, poly in enumerate(polygons):
        if signed_area(poly) == 0:
            return f"Polygon #{i + 1} has zero area."
    rings = [LinearRing(poly) for poly in polygons]
    for i, ring in enumerate(rings):
        if not ring.is_simple:
            return f"Polygon #{i + 1} intersects itself."
    for (i, a), (j, b) in combinations(enumerate(rings), 2):
        if a.intersects(b):
            return f"Polygons #{i + 1} and #{j + 1} touch or cross each other."
    return None


if __name__ == "__main__":
    root = tk.Tk()
    PolygonApp(root)
    root.mainloop()
