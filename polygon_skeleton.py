"""
Draw closed polygons and compute their straight skeleton.

Polygons are combined with the even-odd rule: a polygon drawn inside another
one becomes a hole, a polygon drawn inside a hole becomes an island, and
polygons drawn side by side are separate parts. The skeleton can be computed
for the inside of the polygons, the outside (everything else, including the
inside of holes), or both. The fold-and-cut mode adds the perpendicular
creases of the straight skeleton method (see fold_and_cut.py), treating the
canvas as the sheet of paper, and the mountain/valley mode shows which way
to fold them (see mountain_valley.py).

Dependencies:
    pip install -r requirements.txt
"""

import math
import tkinter as tk
from itertools import combinations
from tkinter import ttk, messagebox

from compas_cgal.straight_skeleton_2 import interior_straight_skeleton_with_holes
from shapely import LinearRing

import fold_and_cut
import mountain_valley

GRID_SIZE = 20  # spacing of the grid points, on both grids
# The triangle grid's row spacing, GRID_SIZE * sqrt(3) / 2, rounded to a
# multiple of 2**-36. With so few significant bits, multiplying it by a row
# number is exact, so grid points in line are exactly in line. Otherwise
# rounding errors would put them slightly off, and CGAL would see a corner.
TRIANGLE_ROW_HEIGHT = round(GRID_SIZE * math.sqrt(3) / 2 * 2**36) / 2**36
CLOSE_RADIUS = 12
POINT_RADIUS = 4
FILL_COLOR = "#e3ecf9"

INSIDE = "inside skeleton"
OUTSIDE = "outside skeleton"
FULL = "full skeleton"
FOLD_AND_CUT = "fold-and-cut creases"
MOUNTAIN_VALLEY = "mountain/valley folds"

SQUARE_GRID = "square"
TRIANGLE_GRID = "triangle"
NO_GRID = "none"


class PolygonApp:
    def __init__(self, root):
        self.root = root
        root.title("Polygon Straight Skeleton")

        toolbar = ttk.Frame(root)
        toolbar.pack(side=tk.TOP, fill=tk.X)

        ttk.Label(toolbar, text="Grid:").pack(side=tk.LEFT, padx=(4, 0))
        self.grid_var = tk.StringVar(value=SQUARE_GRID)
        grid_box = ttk.Combobox(toolbar, textvariable=self.grid_var,
                                values=(SQUARE_GRID, TRIANGLE_GRID, NO_GRID),
                                state="readonly", width=8)
        grid_box.pack(side=tk.LEFT, padx=4, pady=4)
        grid_box.bind("<<ComboboxSelected>>", lambda _event: self.redraw())

        ttk.Label(toolbar, text="Show:").pack(side=tk.LEFT, padx=(8, 0))
        self.mode_var = tk.StringVar(value=INSIDE)
        mode_box = ttk.Combobox(toolbar, textvariable=self.mode_var,
                                values=(INSIDE, OUTSIDE, FULL, FOLD_AND_CUT,
                                        MOUNTAIN_VALLEY),
                                state="readonly", width=20)
        mode_box.pack(side=tk.LEFT, padx=4, pady=4)
        mode_box.bind("<<ComboboxSelected>>", self.on_mode_change)

        ttk.Button(toolbar, text="Compute",
                   command=self.compute_skeleton).pack(side=tk.LEFT, padx=4, pady=4)
        ttk.Button(toolbar, text="Undo point",
                   command=self.undo).pack(side=tk.LEFT, padx=4, pady=4)
        ttk.Button(toolbar, text="Clear",
                   command=self.clear).pack(side=tk.LEFT, padx=4, pady=4)

        self.status = ttk.Label(
            root,
            text="Click to add points. Click near the first point (red) to close.",
        )
        self.status.pack(side=tk.BOTTOM, fill=tk.X, padx=4, pady=2)

        self.canvas = tk.Canvas(root, bg="white", width=900, height=650,
                                highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.canvas.bind("<Motion>", self.on_motion)
        self.canvas.bind("<Leave>", self.on_leave)
        self.canvas.bind("<Configure>", self.on_resize)

        self.polygons = []
        self.points = []
        self.skeleton_edges = []
        self.perpendiculars = []  # (polyline, finished) pairs
        self.folds = []  # (a, b, "M" or "V") triples
        self.show_skeleton = False
        self.hover = None
        self.drag_target = None
        self.drag_moved = False

    # --- input handling ---------------------------------------------------

    def snap(self, x, y):
        return snap_to_grid(x, y, self.grid_var.get())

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

    def on_mode_change(self, _event):
        if self.show_skeleton:
            self.compute_skeleton(silent=True)

    def on_resize(self, _event):
        # The canvas is the paper, so the creases depend on its size.
        if self.show_skeleton:
            self.compute_skeleton(silent=True)
        else:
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
            self.perpendiculars = []
            self.folds = []
            self.show_skeleton = False
            self.set_status(
                f"Reopened last polygon ({len(self.points)} vertices)."
            )
        self.redraw()

    def clear(self):
        self.polygons = []
        self.points = []
        self.skeleton_edges = []
        self.perpendiculars = []
        self.folds = []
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
        for line in grid_lines(self.grid_var.get(), self.canvas.winfo_width(),
                               self.canvas.winfo_height()):
            self.canvas.create_line(line, fill="#eee")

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
        if self.folds:
            for a, b, fold in self.folds:
                color = "#d23" if fold == "M" else "#1f5fd0"
                self.canvas.create_line(a, b, fill=color, width=2)
            return
        for (x1, y1), (x2, y2) in self.skeleton_edges:
            self.canvas.create_line(x1, y1, x2, y2,
                                    fill="#d23", width=2)
        for polyline, finished in self.perpendiculars:
            if finished:
                self.canvas.create_line(polyline, fill="#2a9d55", width=1)
            else:
                self.canvas.create_line(polyline, fill="#f08c00", width=1)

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
            self.perpendiculars = []
            self.folds = []
            if silent:
                self.set_status(f"Can't compute skeleton: {problem}")
            else:
                messagebox.showerror("Invalid polygons", problem)
            self.redraw()
            return

        mode = self.mode_var.get()
        self.skeleton_edges, self.perpendiculars, folds, errors = \
            compute_creases(self.polygons, mode,
                            self.canvas.winfo_width(), self.canvas.winfo_height())
        self.folds = folds or []
        unfinished = [p for p, finished in self.perpendiculars if not finished]

        if errors:
            msg = "; ".join(f"{label}: {e}" for label, e in errors)
            if silent:
                self.set_status(f"Skeleton error: {msg}")
            else:
                messagebox.showerror("Skeleton error",
                                     f"Could not compute the skeleton:\n{msg}")
        elif unfinished:
            self.set_status(
                f"{len(unfinished)} perpendicular(s) (orange) still bounce "
                f"around after {fold_and_cut.MAX_BOUNCES} bounces: the "
                "straight skeleton method may not work for this shape."
            )
        elif mode == MOUNTAIN_VALLEY and folds is None:
            self.set_status(
                "No mountain/valley assignment makes these creases fold flat: "
                "the straight skeleton method needs other creases here."
            )
        elif mode == MOUNTAIN_VALLEY:
            self.set_status(
                f"Mountain folds (red) and valley folds (blue) for "
                f"{len(self.polygons)} polygon(s)."
            )
        else:
            self.set_status(
                f"{mode.capitalize()} of {len(self.polygons)} polygon(s)."
            )
        self.redraw()


def snap_to_grid(x, y, grid):
    """The point of the given grid nearest to (x, y), or (x, y) with no grid.

    The triangle grid's points are the corners of equilateral triangles with
    horizontal bases: rows TRIANGLE_ROW_HEIGHT apart, with every other row shifted
    sideways by half a GRID_SIZE.
    """
    if grid == SQUARE_GRID:
        return (round(x / GRID_SIZE) * GRID_SIZE,
                round(y / GRID_SIZE) * GRID_SIZE)
    if grid == TRIANGLE_GRID:
        # Each point's nearest-point region is a hexagon reaching less than a
        # row height up and down, so the row above y or the one below has it.
        nearest = []
        row_below = math.floor(y / TRIANGLE_ROW_HEIGHT)
        for row in (row_below, row_below + 1):
            shift = GRID_SIZE / 2 if row % 2 else 0
            nearest.append((round((x - shift) / GRID_SIZE) * GRID_SIZE + shift,
                            row * TRIANGLE_ROW_HEIGHT))
        return min(nearest, key=lambda p: math.dist(p, (x, y)))
    return (x, y)


def grid_lines(grid, width, height):
    """The lines to draw for the given grid on a width x height canvas.

    Returns (x1, y1, x2, y2) tuples, which may stick out of the canvas.
    """
    if grid == SQUARE_GRID:
        return ([(x, 0, x, height) for x in range(0, width, GRID_SIZE)]
                + [(0, y, width, y) for y in range(0, height, GRID_SIZE)])
    if grid == TRIANGLE_GRID:
        # Besides the rows, the triangle sides run at 60 degrees to them in
        # both directions, through the points of the top row.
        dx = height / math.sqrt(3)  # their sideways run from top to bottom
        n = math.ceil(dx / GRID_SIZE)
        return ([(0, row * TRIANGLE_ROW_HEIGHT, width, row * TRIANGLE_ROW_HEIGHT)
                 for row in range(math.ceil(height / TRIANGLE_ROW_HEIGHT))]
                + [(k * GRID_SIZE, 0, k * GRID_SIZE + dx, height)
                   for k in range(-n, math.ceil(width / GRID_SIZE) + 1)]
                + [(k * GRID_SIZE, 0, k * GRID_SIZE - dx, height)
                   for k in range(0, math.ceil(width / GRID_SIZE) + n + 1)])
    return []


def compute_creases(polygons, mode, width, height):
    """Compute the skeleton, and in fold-and-cut mode the perpendiculars too.

    The paper is the width x height rectangle at the origin. Returns
    (skeleton_edges, perpendiculars, folds, errors): the perpendiculars as
    (polyline, finished) pairs, and the errors as (label, exception) pairs
    for the regions CGAL failed on, in which case there are no perpendiculars.
    In mountain/valley mode, folds holds (a, b, "M" or "V") for each crease
    piece, unless some perpendiculars don't finish or the creases can't fold
    flat; otherwise it's None.
    """
    # Each region to skeletonize is a (label, outer, holes, inside) tuple.
    regions = []
    if mode != OUTSIDE:
        regions += [(f"polygon #{i + 1}", polygons[i],
                     [polygons[j] for j in holes], True)
                    for i, holes in group_holes(polygons)]
    if mode != INSIDE:
        # The outside is the inside of a huge frame around everything:
        # with the frame added, the even-odd rule turns the outermost
        # polygons into holes of the frame and holes into outer polygons.
        frame = outside_frame(polygons, width, height)
        rings = [frame] + polygons
        regions += [("outside" if i == 0 else f"polygon #{i}", rings[i],
                     [rings[j] for j in holes], False)
                    for i, holes in group_holes(rings)]

    edges = []
    errors = []
    skeletons = []  # (arcs, contours, inside) per region, for the creases
    for label, outer, holes, inside in regions:
        try:
            arcs = skeleton_arcs(outer, holes)
        except Exception as e:
            errors.append((label, e))
            continue
        edges += arcs
        skeletons.append((arcs, [outer] + holes, inside))

    perpendiculars = []
    folds = None
    if mode in (FOLD_AND_CUT, MOUNTAIN_VALLEY) and not errors:
        cut_edges = [(poly[i - 1], poly[i]) for poly in polygons
                     for i in range(len(poly))]
        finished, unfinished = fold_and_cut.perpendiculars(
            skeletons, cut_edges, width, height)
        perpendiculars = ([(p, True) for p in finished]
                          + [(p, False) for p in unfinished])
        if mode == MOUNTAIN_VALLEY and not unfinished:
            folds = mountain_valley.assign(
                polygons, edges + finished,
                fold_and_cut.skeleton_folds(skeletons), width, height)
    return edges, perpendiculars, folds, errors


def skeleton_arcs(outer, holes):
    """Straight skeleton of a polygon with holes, as a list of segments."""
    # CGAL expects the outer boundary counter-clockwise and the holes
    # clockwise in the usual y-up convention, i.e. positive and negative
    # signed area. Tkinter's y-down coordinates mirror the picture, which
    # doesn't change the skeleton, so they're passed through directly.
    def contour(poly, ccw):
        if (signed_area(poly) > 0) != ccw:
            poly = poly[::-1]
        return [(x, y, 0.0) for x, y in poly]

    result = interior_straight_skeleton_with_holes(
        contour(outer, True), [contour(h, False) for h in holes],
        as_graph=False)
    points, ids, edges, types = result  # type: ignore  # a tuple, not a Graph
    pos = merge_close_points({i: (p[0], p[1]) for i, p in zip(ids, points)})
    # Edge type 2 is the polygon boundary itself.
    arcs = {frozenset((pos[a], pos[b])) for (a, b), t in zip(edges, types)
            if t != 2 and pos[a] != pos[b]}
    return [tuple(arc) for arc in arcs]


def merge_close_points(points, tol=1e-7):
    """Map {key: (x, y)} to representative points, merging near-duplicates.

    Symmetric shapes make CGAL emit several skeleton nodes at almost the same
    point, joined by zero-length arcs; this turns them into a single node.
    """
    cell = 10 * tol
    grid = {}
    merged = {}
    for key, (x, y) in points.items():
        cx, cy = math.floor(x / cell), math.floor(y / cell)
        rep = next((r for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                    for r in grid.get((cx + dx, cy + dy), ())
                    if math.dist(r, (x, y)) <= tol), None)
        if rep is None:
            rep = (float(x), float(y))
            grid.setdefault((cx, cy), []).append(rep)
        merged[key] = rep
    return merged


def outside_frame(polygons, width, height):
    """A rectangle around the polygons, far enough out not to affect the view.

    The frame's own wavefront can only change the skeleton at points farther
    than (margin - d) / 2 from the polygons' bounding box, where d is that
    box's diagonal. So a margin of three times the diagonal of the box holding
    both the polygons and the canvas keeps everything on the canvas exact.
    """
    xs = [0, width] + [x for poly in polygons for x, _ in poly]
    ys = [0, height] + [y for poly in polygons for _, y in poly]
    margin = 3 * math.hypot(max(xs) - min(xs), max(ys) - min(ys))
    x0, y0 = min(xs) - margin, min(ys) - margin
    x1, y1 = max(xs) + margin, max(ys) + margin
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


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
