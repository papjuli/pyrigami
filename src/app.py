"""
Draw a multipolygon and compute the folds that cut it out by fold-and-cut.

The fold-and-cut problem asks how to fold a sheet of paper flat so that a
single straight cut cuts out a given shape: all of the shape's edges must
land on one line, with no other part of the paper on it. Here the canvas
shows part of a big sheet of paper and the shape is a multipolygon drawn on
it, its polygons combined with the even-odd rule: a polygon drawn inside
another one becomes a hole, a polygon drawn inside a hole becomes an
island, and polygons drawn side by side are separate parts.

The folds come from the straight skeleton method of Demaine, Demaine and
Lubiw. Its crease pattern is the straight skeleton of the inside and the
outside of the polygons, plus perpendiculars to the cut edges (see
fold_and_cut.py). The mountain/valley mode shows which way to fold each
crease (see mountain_valley.py), folding them as Geometric Folding
Algorithms does where it can, which leaves some perpendiculars unfolded
(see shadow_tree.py). The other modes show the steps leading up to it: the
skeleton of the inside, of the outside (everything else, including the
inside of holes), or of both; the crease pattern without its folds; and its
corridors, the regions the perpendiculars cut the plane into, on which the
book builds its proof that the creases fold flat (see corridors.py).

Two more modes show the disk-packing method of Bern, Demaine, Eppstein and
Hayes (see disk_packing.py), which works for every shape, but makes many
more creases, and needs the polygons inside the paper. The disk packing
mode shows the ribbons around the polygons and the disks packed around
them, with the triangles and quadrangles they make. The disk-method creases
mode shows all the creases, but not yet which way they fold.

The Show menu lists each method's modes in a section of its own. The mode
picked is computed right away, and again after each change to the polygons
or the paper. Above the sections, the polygons only mode, the one the app
starts in, computes nothing and shows just the polygons.

Dragging a closed polygon's vertex moves it. Pressing on one of its edges
adds a vertex there, at the nearest grid point, which drags the same way.
Right-clicking a polygon, on its edge or inside it, opens a menu to remove
it. At a vertex, the menu can remove just that vertex instead, while the
polygon keeps at least three. The same works at the points of the polygon
being drawn. Undo, or Ctrl+Z, takes back these changes one at a time, as
well as adding points, closing polygons and clearing, and Redo, or Ctrl+Y
or Ctrl+Shift+Z, makes them again.

Rolling the scroll wheel zooms in and out around the mouse, and dragging
with the wheel pressed down pans. Ctrl+0 goes back to 100%, with the middle
of the paper in the middle of the canvas. The paper is four times the
canvas's starting size each way, so zoomed all the way out, to 25%, the
canvas still shows only paper. Beyond its edge is grey, where the polygons
and the creases still show, but not the fill or the grid.

The File menu saves the closed polygons to a file, with the grid, and opens
them again, in place of the scene, which Undo takes back, switching to their
grid (see polygon_file.py). It also
saves what the canvas shows, as it shows it, as a PDF, PNG or SVG file to
print (see canvas_export.py).

Dependencies:
    pip install -r requirements.txt
"""

import math
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont
from typing import NamedTuple

from shapely import Point, Polygon, box, get_parts
from shapely.geometry.polygon import orient

from . import canvas_export
from . import disk_packing
from . import fold_and_cut
from . import mountain_valley
from . import polygon_file
from .corridors import find_corridors
from .geometry import (find_polygon_problem, group_holes, nesting_depths,
                       outside_frame, plane_bounds, point_in_polygon,
                       signed_area, skeleton_arcs)
from .shadow_tree import hangings, split_perpendiculars

GRID_SIZE = 20  # spacing of the grid points, on both grids
# The triangle grid's row spacing, GRID_SIZE * sqrt(3) / 2, rounded to a
# multiple of 2**-36. With so few significant bits, multiplying it by a row
# number is exact, so grid points in line are exactly in line. Otherwise
# rounding errors would put them slightly off, and CGAL would see a corner.
TRIANGLE_ROW_HEIGHT = round(GRID_SIZE * math.sqrt(3) / 2 * 2**36) / 2**36
CLOSE_RADIUS = 12
POINT_RADIUS = 4
GRAB_RADIUS = POINT_RADIUS + 4  # how near a vertex a press grabs it
EDGE_RADIUS = 5  # how near an edge a press adds a vertex to it
FILL_COLOR = "#e3ecf9"
OFF_PAPER_COLOR = "#d6d6d6"
PAPER_EDGE_COLOR = "#888"

# Each step of the scroll wheel zooms by a quarter of a doubling, from 25%
# to 1600%.
ZOOM_STEPS_PER_DOUBLING = 4
MIN_ZOOM_LEVEL = -2 * ZOOM_STEPS_PER_DOUBLING
MAX_ZOOM_LEVEL = 4 * ZOOM_STEPS_PER_DOUBLING

# The canvas's size until the window is resized. Saved at 96 pixels to the
# inch, it prints at 10.9 x 8.2 in: just inside letter or A4 paper turned
# sideways, but not inside most printers' margins, so printing may need to
# shrink it a little to fit the page.
CANVAS_WIDTH, CANVAS_HEIGHT = 1050, 790
# The paper, from (0, 0) to (PAPER_WIDTH, PAPER_HEIGHT), the size the canvas
# shows it at 25%, so that zoomed all the way out, it still shows only paper.
PAPER_WIDTH, PAPER_HEIGHT = 4 * CANVAS_WIDTH, 4 * CANVAS_HEIGHT

# What the Show menu can show: just the polygons, or what one of the two
# methods computes for them, in the menu's section for that method.
POLYGONS_ONLY = "polygons only"
INSIDE = "inside skeleton"
OUTSIDE = "outside skeleton"
FULL = "full skeleton"
FOLD_AND_CUT = "fold-and-cut creases"
CORRIDORS = "corridors"
MOUNTAIN_VALLEY = "mountain/valley folds"
SKELETON_MODES = (INSIDE, OUTSIDE, FULL, FOLD_AND_CUT, CORRIDORS,
                  MOUNTAIN_VALLEY)
DISK_PACKING = "disk packing"
DISK_CREASES = "disk-method creases"
DISK_MODES = (DISK_PACKING, DISK_CREASES)
MODE_SECTIONS = (("Straight skeleton method", SKELETON_MODES),
                 ("Disk-packing method", DISK_MODES))

# The disk-packing method's colours, as in the book's figures: the gaps
# between the disks yellow, the disks blue and the ribbons pink.
GAP_COLOR = "#fbf1bf"
DISK_COLOR = "#bcd0ea"
DISK_OUTLINE = "#7f9cc4"
RIBBON_COLOR = "#f5c4d0"
MOLECULE_EDGE_COLOR = "#e2553a"
# The colours of its kinds of creases, drawn in this order.
DISK_CREASE_COLORS = {
    disk_packing.SINK: "#d9d3f1",
    disk_packing.EDGE: "#555",
    disk_packing.PERPENDICULAR: "#2a9d55",
    disk_packing.ACTIVE_PATH: "#d23",
    disk_packing.BISECTOR: "#d23",
}

# Fill colours for the corridors: cool ones for linear corridors, warm ones
# for circular corridors.
LINEAR_COLORS = ("#cfe2f3", "#d9ead3", "#fff2cc", "#e4d7f5", "#d0e0e3")
CIRCULAR_COLORS = ("#f4b183", "#f9d38c", "#ea9999")

SQUARE_GRID = "square"
TRIANGLE_GRID = "triangle"
# The triangle grid turned a quarter turn, so that one direction is vertical.
VERTICAL_TRIANGLE_GRID = "triangle (vertical)"
NO_GRID = "none"
# The grids, by their names in the Grid box, which polygon files use too.
GRIDS = (SQUARE_GRID, TRIANGLE_GRID, VERTICAL_TRIANGLE_GRID, NO_GRID)

# The file types to save the drawing as, by their names in the save dialog.
SAVE_TYPES = {"PDF": ".pdf", "PNG image": ".png", "SVG image": ".svg"}
# The file type to save the polygons as, in the dialogs to save and open them.
POLYGON_TYPES = [("Polygons", "*" + polygon_file.EXTENSION)]


class PolygonApp:
    def __init__(self, root):
        self.root = root
        root.title("Fold and Cut")

        toolbar = ttk.Frame(root)
        toolbar.pack(side=tk.TOP, fill=tk.X)

        # A menu rather than buttons, as a button for each would make the
        # toolbar wider than the canvas.
        file_button = ttk.Menubutton(toolbar, text="File")
        file_button.pack(side=tk.LEFT, padx=4, pady=4)
        self.file_menu = tk.Menu(file_button, tearoff=0)
        self.file_menu.add_command(label="Open polygons…",
                                   accelerator="Ctrl+O",
                                   command=self.open_polygons)
        root.bind("<Control-o>", self.open_polygons)
        self.file_menu.add_command(label="Save polygons…",
                                   accelerator="Ctrl+Shift+S",
                                   command=self.save_polygons)
        root.bind("<Control-S>", self.save_polygons)  # Ctrl+Shift+S
        self.file_menu.add_separator()
        self.file_menu.add_command(label="Save as PDF/image…",
                                   accelerator="Ctrl+S", command=self.save)
        root.bind("<Control-s>", self.save)
        file_button.configure(menu=self.file_menu)

        ttk.Label(toolbar, text="Grid:").pack(side=tk.LEFT, padx=(4, 0))
        self.grid_var = tk.StringVar(value=SQUARE_GRID)
        grid_box = ttk.Combobox(toolbar, textvariable=self.grid_var,
                                values=GRIDS, state="readonly", width=16)
        grid_box.pack(side=tk.LEFT, padx=4, pady=4)
        grid_box.bind("<<ComboboxSelected>>", lambda _event: self.redraw())

        ttk.Label(toolbar, text="Show:").pack(side=tk.LEFT, padx=(8, 0))
        self.mode_var = tk.StringVar(value=POLYGONS_ONLY)
        # A menu rather than a combobox, for its sections: a heading for
        # each method, which can't be picked, above the modes it offers.
        mode_button = ttk.Menubutton(toolbar, textvariable=self.mode_var,
                                     width=20)
        mode_button.pack(side=tk.LEFT, padx=4, pady=4)
        self.mode_menu = tk.Menu(mode_button, tearoff=0)
        heading_font = tkfont.nametofont("TkMenuFont").copy()
        heading_font.configure(weight="bold")
        self.mode_menu.add_radiobutton(
            label=POLYGONS_ONLY, variable=self.mode_var, value=POLYGONS_ONLY,
            command=self.on_mode_change)
        for heading, modes in MODE_SECTIONS:
            self.mode_menu.add_separator()
            self.mode_menu.add_command(label=heading, font=heading_font,
                                       state=tk.DISABLED)
            for mode in modes:
                self.mode_menu.add_radiobutton(
                    label=mode, variable=self.mode_var, value=mode,
                    command=self.on_mode_change)
        mode_button.configure(menu=self.mode_menu)

        self.undo_button = ttk.Button(toolbar, text="Undo", command=self.undo,
                                      state=tk.DISABLED)
        self.undo_button.pack(side=tk.LEFT, padx=4, pady=4)
        root.bind("<Control-z>", self.undo)
        self.redo_button = ttk.Button(toolbar, text="Redo", command=self.redo,
                                      state=tk.DISABLED)
        self.redo_button.pack(side=tk.LEFT, padx=4, pady=4)
        root.bind("<Control-y>", self.redo)
        root.bind("<Control-Z>", self.redo)  # Ctrl+Shift+Z
        ttk.Button(toolbar, text="Clear",
                   command=self.clear).pack(side=tk.LEFT, padx=4, pady=4)
        # The save dialog starts with the file type saved last.
        self.save_type = tk.StringVar(root, value=next(iter(SAVE_TYPES)))
        # The polygon file opened or saved last, for the dialogs to start
        # with, or None.
        self.polygons_path = None

        # The status bar is always two lines high, room enough for the
        # longest messages at the canvas's starting width, wrapped to fit.
        # It doesn't ask for the width or height of its text, as a long
        # message would otherwise widen the window, and with it what's
        # saved to print.
        statusbar = ttk.Frame(root)
        statusbar.pack_propagate(False)
        statusbar.pack(side=tk.BOTTOM, fill=tk.X)
        self.zoom_label = ttk.Label(statusbar, foreground="#666")
        self.zoom_label.pack(side=tk.RIGHT, anchor=tk.N, padx=4, pady=2)
        self.status = ttk.Label(statusbar, text="\n", anchor=tk.NW,
                                justify=tk.LEFT)
        statusbar.configure(height=self.status.winfo_reqheight() + 4)
        self.status.configure(
            text="Click to add points. Click near the first point (red) to "
                 "close. Right-click a point to remove it or the polygon.")
        self.status.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=4,
                         pady=2)
        self.status.bind("<Configure>", lambda event: self.status.configure(
            wraplength=event.width))

        # The toolbar fits in the canvas's width, as a wider toolbar would
        # widen the window, and with it what's saved to print.
        self.canvas = tk.Canvas(root, bg="white", width=CANVAS_WIDTH,
                                height=CANVAS_HEIGHT, highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        # Tk numbers the right mouse button 2 on macOS and 3 elsewhere, and
        # the middle one, the scroll wheel pressed down, the other way round.
        aqua = root.tk.call("tk", "windowingsystem") == "aqua"
        right, middle = (2, 3) if aqua else (3, 2)
        self.canvas.bind(f"<ButtonPress-{right}>", self.on_right_press)
        self.menu = tk.Menu(self.canvas, tearoff=0)  # the right-click menu
        self.canvas.bind("<Motion>", self.on_motion)
        self.canvas.bind("<Leave>", self.on_leave)
        self.canvas.bind("<Configure>", self.on_resize)
        # Tk 8.6 on X11 sends the scroll wheel's steps as presses of
        # buttons 4 and 5, and elsewhere, or in later versions, as
        # <MouseWheel> events.
        self.canvas.bind("<Button-4>", lambda event: self.zoom(1, event))
        self.canvas.bind("<Button-5>", lambda event: self.zoom(-1, event))
        self.canvas.bind("<MouseWheel>", self.on_wheel)
        # Tk 8.6 on macOS counts a step of the wheel as 1 in <MouseWheel>
        # events' delta, and the rest count it as 120, and smooth scrolling
        # as less.
        self.wheel_step = 1 if aqua and tk.TkVersion < 8.7 else 120
        self.wheel_turned = 0  # the wheel's turn not yet zoomed by, in steps
        self.canvas.bind(f"<ButtonPress-{middle}>", self.on_pan_start)
        self.canvas.bind(f"<B{middle}-Motion>", self.on_pan)
        self.canvas.bind(f"<ButtonRelease-{middle}>", self.on_pan_end)
        root.bind("<Control-Key-0>", self.reset_view)
        # The paper's width and height, which the creases depend on; see
        # resize_paper() to change them.
        self.paper_size: tuple[float, float] = (PAPER_WIDTH, PAPER_HEIGHT)
        self.view = self.home_view(CANVAS_WIDTH, CANVAS_HEIGHT)
        # The canvas point and the view a pan started from, until it ends.
        self.pan_start = None
        self.update_zoom_label()

        self.polygons = []
        self.points = []
        self.skeleton_edges = []
        self.perpendiculars = []  # (polyline, finished) pairs
        self.folds = []  # (a, b, "M" or "V") triples
        self.corridors = []
        self.unfolded = []  # parts of perpendiculars the folds leave unfolded
        self.against_default = set()  # skeleton pieces folding the other way
        # In the disk modes, the disk_packing.DiskMethod, and the mode it's
        # shown in.
        self.disks: disk_packing.DiskMethod | None = None
        self.disk_mode = None
        self.hover = None
        self.drag_target = None
        self.drag_moved = False
        # The (poly_idx, i) edge pressed on, until its new vertex is added.
        self.new_vertex_edge: tuple[int, int] | None = None
        # The changes to undo, last one last, each a (description, scene)
        # pair with the scene from before the change (see scene()).
        self.history = []
        # The changes undone, to redo, last one undone last, each with the
        # scene from after the change.
        self.redo_history = []
        # The same pair for the drag in progress, to remember when it ends.
        self.drag_start = None

    # --- input handling ---------------------------------------------------

    def snap(self, x, y):
        """The point to put at (x, y) in the plane: the nearest grid point,
        or with no grid, (x, y) rounded to about a pixel on the canvas.

        It's rounded to a whole number of units at 100% and below, as on
        the canvas before zooming, and to a power of two's fraction of a
        unit, no bigger than a pixel, when zoomed in, keeping the
        coordinates to a few significant bits.
        """
        grid = self.grid_var.get()
        if grid != NO_GRID:
            return snap_to_grid(x, y, grid)
        n = 2 ** max(0, math.ceil(self.view.level / ZOOM_STEPS_PER_DOUBLING))
        return round(x * n) / n, round(y * n) / n

    def radius(self, pixels):
        """A radius of pixels on the canvas, in the plane's units."""
        return pixels / self.view.zoom

    def plane_point(self, event):
        """The point in the plane under the mouse."""
        return self.view.to_plane(event.x, event.y)

    def find_vertex(self, x, y):
        """Return (poly_idx, vert_idx) of a closed-polygon vertex near (x, y), or None."""
        r2 = self.radius(GRAB_RADIUS) ** 2
        for pi, poly in enumerate(self.polygons):
            for vi, (px, py) in enumerate(poly):
                if (x - px) ** 2 + (y - py) ** 2 <= r2:
                    return (pi, vi)
        return None

    def find_point(self, x, y):
        """Return the index of a point being drawn near (x, y), or None."""
        r2 = self.radius(GRAB_RADIUS) ** 2
        return next((i for i, (px, py) in enumerate(self.points)
                     if (x - px) ** 2 + (y - py) ** 2 <= r2), None)

    def on_press(self, event):
        px, py = self.plane_point(event)
        target = self.find_vertex(px, py)
        if target is not None:
            self.drag_target = target
            self.drag_moved = False
            self.drag_start = ("moving a vertex", self.scene())
            return

        edge = nearest_edge(self.polygons, px, py, self.radius(EDGE_RADIUS))
        if edge is not None:
            self.drag_target = None
            self.drag_moved = False
            self.drag_start = ("adding a vertex", self.scene())
            self.new_vertex_edge = edge
            self.add_vertex(edge, self.snap(px, py))
            return

        x, y = self.snap(px, py)

        if len(self.points) >= 3:
            x0, y0 = self.points[0]
            if (x - x0) ** 2 + (y - y0) ** 2 <= self.radius(CLOSE_RADIUS) ** 2:
                self.remember(f"closing polygon #{len(self.polygons) + 1}")
                self.polygons.append(list(self.points))
                self.points = []
                self.hover = None
                self.set_status(
                    f"Closed polygon #{len(self.polygons)}. "
                    "Click to start another. Drag a vertex to move it, "
                    "press on an edge to add one, or right-click to remove "
                    "a vertex or polygon."
                )
                # The new polygon may be a hole that changes an existing
                # skeleton, so keep what's shown up to date.
                self.compute_skeleton(silent=True)
                return

        if self.points and (x, y) == self.points[-1]:
            return

        self.remember("adding a point")
        self.points.append((x, y))
        self.set_status(
            f"{len(self.points)} point(s) in current polygon."
        )
        self.redraw()

    def add_vertex(self, edge, pos):
        """Add a vertex at pos to the (poly_idx, i) edge, and start dragging it.

        While pos is one of the edge's ends, this waits for the drag to move
        it off, not to repeat that vertex.
        """
        pi, i = edge
        poly = self.polygons[pi]
        if pos in (poly[i], poly[(i + 1) % len(poly)]):
            return
        poly.insert(i + 1, pos)
        self.new_vertex_edge = None
        self.drag_target = (pi, i + 1)
        self.drag_moved = True
        self.set_status(f"Added a vertex to polygon #{pi + 1}.")
        self.redraw()

    def on_drag(self, event):
        new_pos = self.snap(*self.plane_point(event))
        if self.new_vertex_edge is not None:
            self.add_vertex(self.new_vertex_edge, new_pos)
            return
        if self.drag_target is None:
            return
        pi, vi = self.drag_target
        if self.polygons[pi][vi] == new_pos:
            return
        self.polygons[pi][vi] = new_pos
        self.drag_moved = True
        self.redraw()

    def on_release(self, _event):
        self.new_vertex_edge = None
        drag_start, self.drag_start = self.drag_start, None
        if self.drag_target is None:
            return
        self.drag_target = None
        # A drag back to where it started changes nothing to undo.
        if drag_start is not None and drag_start[1] != self.scene():
            self.remember(*drag_start)
        if self.drag_moved:
            self.compute_skeleton(silent=True)

    def on_right_press(self, event):
        """Show the menu to remove the vertex or polygon right-clicked."""
        if self.fill_menu(*self.plane_point(event)):
            self.menu.tk_popup(event.x_root, event.y_root)

    def fill_menu(self, x, y):
        """Fill the right-click menu for (x, y) in the plane, and return
        whether it has anything in it.

        At a vertex, it offers to remove the vertex or its polygon, and
        elsewhere on a polygon, to remove the polygon. The polygon being
        drawn offers the same at its points.
        """
        self.menu.delete(0, tk.END)
        if self.drag_target is not None or self.new_vertex_edge is not None:
            return False  # not to pull the vertex being dragged from under it
        target = self.find_vertex(x, y)
        if target is not None:
            pi, vi = target
            removable = len(self.polygons[pi]) > 3
            self.menu.add_command(
                label="Remove vertex",
                command=lambda: self.remove_vertex(pi, vi),
                state=tk.NORMAL if removable else tk.DISABLED)
            self.menu.add_command(label=f"Remove polygon #{pi + 1}",
                                  command=lambda: self.remove_polygon(pi))
            if not removable:
                self.set_status(f"Polygon #{pi + 1} has only three vertices, "
                                "so it can't lose one.")
            return True
        i = self.find_point(x, y)
        if i is not None:
            self.menu.add_command(label="Remove point",
                                  command=lambda: self.remove_point(i))
            self.menu.add_command(label="Remove unfinished polygon",
                                  command=self.remove_points)
            return True
        pi = polygon_at(self.polygons, x, y, self.radius(EDGE_RADIUS))
        if pi is not None:
            self.menu.add_command(label=f"Remove polygon #{pi + 1}",
                                  command=lambda: self.remove_polygon(pi))
            return True
        return False

    def remove_vertex(self, pi, vi):
        self.remember("removing a vertex")
        del self.polygons[pi][vi]
        self.set_status(f"Removed a vertex from polygon #{pi + 1}.")
        self.polygons_changed()

    def remove_polygon(self, pi):
        self.remember(f"removing polygon #{pi + 1}")
        del self.polygons[pi]
        self.set_status(f"Removed polygon #{pi + 1}.")
        self.polygons_changed()

    def remove_point(self, i):
        """Remove a point of the polygon being drawn."""
        self.remember("removing a point")
        del self.points[i]
        if not self.points:
            self.hover = None
        self.set_status(
            f"Removed a point: {len(self.points)} point(s) in current "
            "polygon.")
        self.redraw()

    def remove_points(self):
        """Remove the polygon being drawn."""
        self.remember("removing the unfinished polygon")
        self.points = []
        self.hover = None
        self.set_status("Removed the unfinished polygon.")
        self.redraw()

    def polygons_changed(self):
        """Redraw after a change to the closed polygons, keeping what's
        shown for them up to date, or taking it away with the last
        polygon."""
        self.compute_skeleton(silent=True)

    def on_motion(self, event):
        x, y = self.plane_point(event)
        if self.find_vertex(x, y) is not None:
            cursor = "hand2"
        elif nearest_edge(self.polygons, x, y,
                          self.radius(EDGE_RADIUS)) is not None:
            cursor = "plus"
        else:
            cursor = ""
        self.canvas.configure(cursor=cursor)

        if not self.points:
            if self.hover is not None:
                self.hover = None
                self.redraw()
            return
        new_hover = self.snap(x, y)
        if self.hover != new_hover:
            self.hover = new_hover
            self.redraw()

    def on_wheel(self, event):
        """Zoom by the scroll wheel's turn in a <MouseWheel> event, a step
        at a time, keeping what's left of it for the next event."""
        self.wheel_turned += event.delta / self.wheel_step
        steps = math.trunc(self.wheel_turned)
        self.wheel_turned -= steps
        if steps:
            self.zoom(steps, event)

    def zoom(self, steps, event):
        """Zoom in by steps, or out for negative ones, around the mouse."""
        view = self.view.zoomed(steps, event.x, event.y)
        if view != self.view:
            self.view = view
            self.update_zoom_label()
            self.redraw()

    def on_pan_start(self, event):
        self.pan_start = (event.x, event.y, self.view)
        self.canvas.configure(cursor="fleur")

    def on_pan(self, event):
        if self.pan_start is None:
            return
        x, y, view = self.pan_start
        self.view = view.panned(event.x - x, event.y - y)
        self.redraw()

    def on_pan_end(self, _event):
        self.pan_start = None
        self.canvas.configure(cursor="")

    def resize_paper(self, width: float, height: float):
        """Make the paper width x height, from (0, 0) as before, and keep
        the creases shown up to date, as they depend on it. The view stays
        as it is."""
        self.paper_size = (width, height)
        self.compute_skeleton(silent=True)

    def home_view(self, width, height):
        """The view at 100% with the middle of the paper in the middle of a
        width x height canvas."""
        paper_width, paper_height = self.paper_size
        return View(0, (width - paper_width) / 2, (height - paper_height) / 2)

    def reset_view(self, _event=None):
        """Go back to 100%, with the middle of the paper in the middle of
        the canvas."""
        if self.pan_start is not None:
            return  # a key pressed in the middle of a pan
        self.view = self.home_view(*self.canvas_size())
        self.update_zoom_label()
        self.redraw()

    def update_zoom_label(self):
        self.zoom_label.configure(text=f"{self.view.zoom:.0%}")

    def on_mode_change(self):
        """Show what the Show menu now says to, computing it right away.
        Picking a mode is asked for, so its problems show in a dialog."""
        if self.mode_var.get() == POLYGONS_ONLY and self.polygons:
            self.set_status("Showing only the polygons.")
        self.compute_skeleton()

    def on_resize(self, _event):
        self.redraw()  # to show more of the paper, or less

    def on_leave(self, _event):
        self.canvas.configure(cursor="")
        if self.hover is not None:
            self.hover = None
            self.redraw()

    def scene(self):
        """A copy of the polygons and the points being drawn, to undo to."""
        return [list(poly) for poly in self.polygons], list(self.points)

    def remember(self, description, scene=None):
        """Remember the scene from before a change, to undo the change.

        That's the scene now, for a change about to happen, or the scene
        given, for one that's already happened, like a drag.
        """
        self.history.append(
            (description, self.scene() if scene is None else scene))
        # The changes undone came after a scene this change leaves behind.
        self.redo_history = []
        self.update_undo_buttons()

    def undo(self, _event=None):
        """Undo the last change to the scene."""
        self.step_back(self.history, self.redo_history, "Undid")

    def redo(self, _event=None):
        """Redo the last change undone."""
        self.step_back(self.redo_history, self.history, "Redid")

    def step_back(self, changes, reverse, verb):
        """Move the last change from one history to the other, reverse,
        going to its scene.

        Undoing moves it from the undo history to the redo history, and
        redoing moves it back.
        """
        if self.drag_target is not None or self.new_vertex_edge is not None:
            return  # a key pressed in the middle of a drag
        if not changes:
            return
        description, (polygons, points) = changes.pop()
        reverse.append((description, self.scene()))
        self.update_undo_buttons()
        polygons_changed = polygons != self.polygons
        self.polygons, self.points = polygons, points
        self.set_status(f"{verb} {description}.")
        if polygons_changed:
            self.polygons_changed()
        else:
            self.redraw()

    def update_undo_buttons(self):
        """Enable the undo and redo buttons if there's something to do."""
        for button, changes in ((self.undo_button, self.history),
                                (self.redo_button, self.redo_history)):
            button.configure(state=tk.NORMAL if changes else tk.DISABLED)

    def clear(self):
        if self.polygons or self.points:
            self.remember("clearing")
        self.polygons = []
        self.points = []
        self.clear_creases()
        self.set_status("Cleared.")
        self.redraw()

    def clear_creases(self):
        """Stop showing the skeleton or creases, and forget them."""
        self.skeleton_edges = []
        self.perpendiculars = []
        self.folds = []
        self.corridors = []
        self.unfolded = []
        self.against_default = set()
        self.disks = None

    def save(self, _event=None):
        """Save the drawing as a PDF, PNG or SVG file, to print."""
        path = filedialog.asksaveasfilename(
            parent=self.root, title="Save as PDF or image",
            initialfile="fold-and-cut",
            filetypes=[(name, "*" + ext) for name, ext in SAVE_TYPES.items()],
            typevariable=self.save_type)
        if not path:
            return
        # Some dialogs don't add the extension of the chosen file type.
        if not os.path.splitext(path)[1]:
            path += SAVE_TYPES.get(self.save_type.get(), ".pdf")
        try:
            # Leaving out the line following the mouse, and the grey off the
            # paper, not to print it.
            canvas_export.save(self.canvas, path, skip_tags=("hover", "view"))
        except (OSError, ValueError) as e:
            messagebox.showerror("Could not save", str(e))
            return
        self.set_status(f"Saved {path}")

    def polygons_dialog_start(self):
        """The folder, or None, and the file name for the dialogs to open
        or save polygons to start with: the file opened or saved last."""
        if self.polygons_path is None:
            return None, "polygons" + polygon_file.EXTENSION
        return os.path.split(self.polygons_path)

    def save_polygons(self, _event=None):
        """Save the closed polygons to a file, with the grid, to open again
        later (see polygon_file.py)."""
        if not self.polygons:
            self.set_status("There are no polygons to save: close a polygon "
                            "first.")
            return
        directory, name = self.polygons_dialog_start()
        path = filedialog.asksaveasfilename(
            parent=self.root, title="Save polygons", filetypes=POLYGON_TYPES,
            initialdir=directory, initialfile=name)
        if not path:
            return
        # Some dialogs don't add the extension of the file type.
        if not os.path.splitext(path)[1]:
            path += polygon_file.EXTENSION
        try:
            polygon_file.save(path, self.polygons, self.grid_var.get())
        except OSError as e:
            messagebox.showerror("Could not save", str(e))
            return
        self.polygons_path = path
        self.set_status(
            f"Saved {len(self.polygons)} polygon(s) to {path}"
            + (", without the unfinished one." if self.points else "."))

    def open_polygons(self, _event=None):
        """Open polygons saved to a file, in place of the scene, and switch
        to the file's grid, if it names one. Undo takes the scene back, but
        not the grid, which isn't part of the scene."""
        if self.drag_target is not None or self.new_vertex_edge is not None:
            return  # a key pressed in the middle of a drag
        directory, name = self.polygons_dialog_start()
        path = filedialog.askopenfilename(
            parent=self.root, title="Open polygons", filetypes=POLYGON_TYPES,
            initialdir=directory, initialfile=name)
        if not path:
            return
        try:
            polygons, grid = polygon_file.load(path)
            if grid is not None and grid not in GRIDS:
                raise ValueError(
                    f"The file's polygons are on the {grid!r} grid, which "
                    f"this app doesn't have. Its grids are "
                    + ", ".join(map(repr, GRIDS)) + ".")
        except (OSError, ValueError) as e:
            messagebox.showerror("Could not open", str(e))
            return
        self.polygons_path = path
        self.remember(f"opening {os.path.basename(path)}")
        if grid is not None:
            self.grid_var.set(grid)
        self.polygons = polygons
        self.points = []
        self.hover = None
        self.set_status(f"Opened {len(polygons)} polygon(s) from {path}.")
        self.polygons_changed()

    def set_status(self, text):
        self.status.configure(text=text)

    # --- drawing ----------------------------------------------------------

    def redraw(self):
        self.canvas.delete("all")
        if self.corridors:
            self.draw_corridors()
        elif self.disks and self.disk_mode == DISK_PACKING:
            self.draw_disk_packing()
        else:
            self.draw_fill()
            if self.disks:
                self.draw_ribbons()
        self.draw_grid()
        self.draw_off_paper()
        self.draw_polygon()
        self.draw_skeleton()
        # All of that is drawn in the plane's coordinates, so zoom it and
        # move it into view. That leaves the widths of the lines and their
        # dashes alone, as they should be.
        view = self.view
        if view != View():
            self.canvas.scale("all", 0, 0, view.zoom, view.zoom)
            self.canvas.move("all", view.dx, view.dy)
        # The points are drawn on the canvas, so they keep their size.
        self.draw_points()

    def canvas_size(self):
        return self.canvas.winfo_width(), self.canvas.winfo_height()

    def visible_box(self):
        """The box (x0, y0, x1, y1) of the plane on the canvas."""
        return (*self.view.to_plane(0, 0),
                *self.view.to_plane(*self.canvas_size()))

    def draw_off_paper(self):
        """Grey over the plane off the paper on the canvas, with a line
        along the edge of the paper, if it doesn't fill the canvas.

        They're tagged "view" to leave them out of saved files.
        """
        x0, y0, x1, y1 = self.visible_box()
        width, height = self.paper_size
        boxes = [(x0, y0, x1, 0), (x0, height, x1, y1),  # above and below
                 (x0, 0, 0, height), (width, 0, x1, height)]  # left, right
        boxes = [(a, b, c, d) for a, b, c, d in boxes if a < c and b < d]
        for a, b, c, d in boxes:
            self.canvas.create_polygon(a, b, c, b, c, d, a, d,
                                       fill=OFF_PAPER_COLOR, outline="",
                                       tags="view")
        if boxes:
            corners = [(0, 0), (width, 0), (width, height), (0, height)]
            self.canvas.create_line(corners + corners[:1],
                                    fill=PAPER_EDGE_COLOR, tags="view")

    def draw_fill(self):
        # Paint polygons from the outermost inwards, alternating between the
        # fill and the background colour, so holes and islands show up as such.
        depths = nesting_depths(self.polygons)
        for depth, poly in sorted(zip(depths, self.polygons), key=lambda t: t[0]):
            fill = FILL_COLOR if depth % 2 == 0 else "white"
            self.canvas.create_polygon(poly, fill=fill, outline="")

    def draw_corridors(self):
        # Paint the corridors from the outside in, so that the corridors in
        # the holes of another one cover it there.
        colors = corridor_colors(self.corridors)
        outside_in = sorted(zip(self.corridors, colors),
                            key=lambda t: -abs(signed_area(t[0].rings[0])))
        for corridor, color in outside_in:
            self.canvas.create_polygon(corridor.rings[0], fill=color, outline="")

    def draw_disk_packing(self):
        """The regions outside the ribbons, with their disks, and the ribbons,
        as in Figure 17.15(c) of Geometric Folding Algorithms."""
        assert self.disks is not None
        for region in self.disks.regions:
            self.draw_area(region.area, GAP_COLOR)
            for disk in region.disks:
                # Only the part of a disk along an edge inside the region.
                shape = Point(disk.centre).buffer(disk.radius).intersection(
                    region.area)
                for part in get_parts(shape):
                    if part.geom_type == "Polygon":
                        self.canvas.create_polygon(
                            list(part.exterior.coords), fill=DISK_COLOR,
                            outline=DISK_OUTLINE)
        self.draw_ribbons()

    def draw_ribbons(self):
        assert self.disks is not None
        for ribbon in self.disks.ribbons:
            self.draw_area(ribbon, RIBBON_COLOR)

    def draw_area(self, area, color):
        """Fill a shapely polygon or multipolygon, which may have holes."""
        for part in get_parts(area):
            if part.geom_type == "Polygon" and not part.is_empty:
                self.canvas.create_polygon(keyhole(part), fill=color,
                                           outline="")

    def draw_disk_creases(self):
        """In the disk packing mode, the triangles and quadrangles of touching
        disks, and otherwise, the creases of the disk-packing method."""
        assert self.disks is not None
        if self.disk_mode == DISK_PACKING:
            for region in self.disks.regions:
                for i, j in region.edges:
                    self.canvas.create_line(region.disks[i].centre,
                                            region.disks[j].centre,
                                            fill=MOLECULE_EDGE_COLOR)
            return
        for kind, color in DISK_CREASE_COLORS.items():
            for polyline, crease_kind in self.disks.creases:
                if crease_kind == kind:
                    self.canvas.create_line(polyline, fill=color)

    def draw_grid(self):
        """Draw the grid on the paper, where it's on the canvas.

        Off the paper, points still snap to it, but it isn't drawn, to keep
        the grey there plain.
        """
        x0, y0, x1, y1 = self.visible_box()
        width, height = self.paper_size
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, width), min(y1, height)
        if x0 >= x1 or y0 >= y1:
            return
        for line in grid_lines(self.grid_var.get(), x0, y0, x1, y1):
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
            # Tagged to leave it out of saved files: it follows the mouse.
            self.canvas.create_line(x1, y1, x2, y2, fill="#888", dash=(3, 3),
                                    tags="hover")

    def draw_points(self):
        r = POINT_RADIUS
        for poly in self.polygons:
            for point in poly:
                x, y = self.view.to_canvas(*point)
                self.canvas.create_oval(x - r, y - r, x + r, y + r,
                                        fill="#1e6fd9", outline="")
        for i, point in enumerate(self.points):
            x, y = self.view.to_canvas(*point)
            highlight = (i == 0 and len(self.points) >= 3)
            color = "red" if highlight else "#1e6fd9"
            self.canvas.create_oval(x - r, y - r, x + r, y + r,
                                    fill=color, outline="")

    def draw_skeleton(self):
        if self.disks:
            self.draw_disk_creases()
            return
        if self.folds:
            for polyline in self.unfolded:
                self.canvas.create_line(polyline, fill="#999", dash=(4, 3))
            for a, b, fold in self.folds:
                color = "#d23" if fold == "M" else "#1f5fd0"
                dash = (8, 4) if (a, b) in self.against_default else ()
                self.canvas.create_line(a, b, fill=color, width=2, dash=dash)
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
        """Compute what the Show menu says to show for the closed polygons,
        if anything, and redraw. Problems show in the status bar, or unless
        silent, in a dialog."""
        mode = self.mode_var.get()
        if mode == POLYGONS_ONLY or not self.polygons:
            self.clear_creases()
            self.redraw()
            return

        problem = find_polygon_problem(self.polygons)
        if not problem and mode in DISK_MODES:
            problem = disk_packing.disk_method_problem(self.polygons,
                                                       *self.paper_size)
        if problem:
            self.skeleton_edges = []
            self.perpendiculars = []
            self.folds = []
            self.corridors = []
            self.unfolded = []
            self.against_default = set()
            self.disks = None
            if silent:
                self.set_status(f"Can't compute skeleton: {problem}")
            else:
                messagebox.showerror("Invalid polygons", problem)
            self.redraw()
            return

        if mode in DISK_MODES:
            self.compute_disk_method(mode, silent)
            return
        self.disks = None
        creases = compute_creases(self.polygons, mode, *self.paper_size)
        self.skeleton_edges = creases.skeleton
        self.perpendiculars = creases.perpendiculars
        folds, errors = creases.folds, creases.errors
        self.folds = folds or []
        self.unfolded = creases.unfolded
        self.against_default = set(creases.against_default)
        self.corridors = creases.corridors if mode == CORRIDORS else []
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
                "No mountain/valley assignment makes these creases fold flat, "
                "with every perpendicular folded or with the shadow tree's "
                "ones left unfolded: the straight skeleton method needs other "
                "creases here."
            )
        elif mode == CORRIDORS:
            # The corridors are in the plane; count the ones on the paper.
            paper = box(0, 0, *self.paper_size)
            shown = [c for c in self.corridors
                     if Polygon(c.rings[0], c.rings[1:]).intersection(paper).area
                     > 1e-6]
            circular = sum(c.circular for c in shown)
            self.set_status(
                f"{len(shown)} corridor(s) on the paper: "
                f"{len(shown) - circular} linear and {circular} "
                "circular" + (" (in warm colours)." if circular else ".")
            )
        elif mode == MOUNTAIN_VALLEY:
            against = len(self.against_default)
            self.set_status(
                f"Mountain folds (red) and valley folds (blue) for "
                f"{len(self.polygons)} polygon(s), "
                + (f"hanging the shadow tree: {len(self.unfolded)} piece(s) "
                   "of perpendiculars stay unfolded (grey)"
                   if self.unfolded else "with every crease folded")
                + (f"; {against} skeleton crease piece(s) fold against the "
                   "default (dashed)." if against else ".")
            )
        else:
            self.set_status(
                f"{mode.capitalize()} of {len(self.polygons)} polygon(s)."
            )
        self.redraw()

    def compute_disk_method(self, mode, silent):
        """Compute the disk-packing method's creases, to show in the given
        mode (see disk_packing.py)."""
        self.skeleton_edges = []
        self.perpendiculars = []
        self.folds = []
        self.corridors = []
        self.unfolded = []
        self.against_default = set()
        self.disk_mode = mode
        try:
            self.disks = disk_packing.disk_method(self.polygons,
                                                  *self.paper_size)
        except RuntimeError as e:
            self.disks = None
            if silent:
                self.set_status(f"Disk packing error: {e}")
            else:
                messagebox.showerror("Disk packing error",
                                     f"Could not pack the disks:\n{e}")
            self.redraw()
            return
        regions = self.disks.regions
        molecules = [m for region in regions for m in region.molecules]
        triangles = sum(len(m.corners) == 3 for m in molecules)
        if mode == DISK_PACKING:
            self.set_status(
                f"{sum(len(region.disks) for region in regions)} disks pack "
                f"the paper around ribbons {2 * self.disks.eps:.2g} wide, "
                f"making {triangles} triangles and "
                f"{len(molecules) - triangles} quadrangles."
            )
        else:
            folds = max((round(math.log2(len(levels) + 1))
                         for region in regions for levels in region.sink_levels),
                        default=0)
            nested = self.disks.depth - 1
            self.set_status(
                f"{len(self.disks.creases)} creases cut out "
                f"{len(self.polygons)} polygon(s): bisectors (red), "
                f"perpendiculars (green) and molecule edges (grey), with the "
                f"molecules sink-folded up to {folds} times (purple)"
                + (f", and {nested} fold(s) bringing the nested polygons' "
                   "edges onto one line" if nested else "")
                + ". Mountain and valley aren't worked out for this method."
            )
        self.redraw()


class View(NamedTuple):
    """How the canvas shows the plane: zoomed in or out, and panned.

    The point (x, y) in the plane shows at (x * zoom + dx, y * zoom + dy) on
    the canvas, where zoom is 2 ** (level / ZOOM_STEPS_PER_DOUBLING).
    Counting the zoom in steps keeps it exactly 1 at level 0, so the default
    view shows the plane as it is, the paper filling the canvas.
    """
    level: int = 0
    dx: float = 0
    dy: float = 0

    @property
    def zoom(self):
        return 2 ** (self.level / ZOOM_STEPS_PER_DOUBLING)

    def to_canvas(self, x, y):
        """Where the point (x, y) in the plane is on the canvas."""
        return x * self.zoom + self.dx, y * self.zoom + self.dy

    def to_plane(self, x, y):
        """The point in the plane at (x, y) on the canvas."""
        return (x - self.dx) / self.zoom, (y - self.dy) / self.zoom

    def zoomed(self, steps, x, y):
        """This view zoomed in by steps, or out for negative ones, as far as
        it goes, keeping what's at (x, y) on the canvas where it is."""
        level = max(MIN_ZOOM_LEVEL, min(MAX_ZOOM_LEVEL, self.level + steps))
        ratio = View(level).zoom / self.zoom
        return View(level, x - (x - self.dx) * ratio, y - (y - self.dy) * ratio)

    def panned(self, dx, dy):
        """This view with the plane moved by (dx, dy) on the canvas."""
        return View(self.level, self.dx + dx, self.dy + dy)


def snap_to_grid(x, y, grid):
    """The point of the given grid nearest to (x, y), or (x, y) with no grid.

    The triangle grid's points are the corners of equilateral triangles with
    horizontal bases: rows TRIANGLE_ROW_HEIGHT apart, with every other row shifted
    sideways by half a GRID_SIZE. The vertical triangle grid is the same with
    x and y swapped: columns instead of rows.
    """
    if grid == VERTICAL_TRIANGLE_GRID:
        y, x = snap_to_grid(y, x, TRIANGLE_GRID)
        return (x, y)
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


def nearest_edge(polygons, x, y, radius):
    """The polygon edge nearest to (x, y), if it's within radius, or None.

    Returns (poly_idx, i) for the edge from vertex i to the next one.
    """
    best, best_dist = None, radius
    for pi, poly in enumerate(polygons):
        for i, (ax, ay) in enumerate(poly):
            bx, by = poly[(i + 1) % len(poly)]
            dx, dy = bx - ax, by - ay
            length2 = dx * dx + dy * dy
            # The edge's point nearest to (x, y), as a fraction of the way.
            t = (0 if length2 == 0 else
                 max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / length2)))
            dist = math.dist((x, y), (ax + t * dx, ay + t * dy))
            if dist <= best_dist:
                best, best_dist = (pi, i), dist
    return best


def polygon_at(polygons, x, y, radius: float = EDGE_RADIUS):
    """The index of the polygon at (x, y), or None.

    That's the polygon with an edge within radius of it, or else the
    innermost one around it, whose fill shows there: inside a hole, the hole.
    """
    edge = nearest_edge(polygons, x, y, radius)
    if edge is not None:
        return edge[0]
    # Polygons don't cross, so the ones around a point are nested, and the
    # innermost is the smallest.
    return min((i for i, poly in enumerate(polygons)
                if point_in_polygon((x, y), poly)),
               key=lambda i: abs(signed_area(polygons[i])), default=None)


def grid_lines(grid, x0, y0, x1, y1):
    """The lines to draw for the given grid over the box from (x0, y0) to
    (x1, y1), the part of the plane on the canvas.

    Returns (x1, y1, x2, y2) tuples, which may stick out of the box. The
    lines along the box's right and bottom edges are left out, as they'd be
    just off the canvas.
    """
    def indices(start, end, spacing):
        """The k with k * spacing from start up to, but not including, end."""
        return range(math.ceil(start / spacing), math.ceil(end / spacing))

    if grid == SQUARE_GRID:
        return ([(x * GRID_SIZE, y0, x * GRID_SIZE, y1)
                 for x in indices(x0, x1, GRID_SIZE)]
                + [(x0, y * GRID_SIZE, x1, y * GRID_SIZE)
                   for y in indices(y0, y1, GRID_SIZE)])
    if grid == VERTICAL_TRIANGLE_GRID:
        # The triangle grid with x and y swapped.
        return [(b, a, d, c)
                for a, b, c, d in grid_lines(TRIANGLE_GRID, y0, x0, y1, x1)]
    if grid == TRIANGLE_GRID:
        # Besides the rows, the triangle sides run at 60 degrees to them in
        # both directions, through the points of row 0, at x = k * GRID_SIZE.
        # The ones through the box are those whose stretch from its top to
        # its bottom overlaps it sideways.
        run = 1 / math.sqrt(3)  # their sideways run for each unit down
        return ([(x0, row * TRIANGLE_ROW_HEIGHT, x1, row * TRIANGLE_ROW_HEIGHT)
                 for row in indices(y0, y1, TRIANGLE_ROW_HEIGHT)]
                + [(k * GRID_SIZE + y0 * run, y0, k * GRID_SIZE + y1 * run, y1)
                   for k in indices(x0 - y1 * run, x1 - y0 * run, GRID_SIZE)]
                + [(k * GRID_SIZE - y0 * run, y0, k * GRID_SIZE - y1 * run, y1)
                   for k in indices(x0 + y0 * run, x1 + y1 * run, GRID_SIZE)])
    return []


def keyhole(polygon):
    """The points of a polygon with holes as a single ring, for Tk's canvas,
    which can't draw holes.

    The ring goes around the outside, and then from its start to each hole,
    around the hole the other way, and back. The way to each hole and back
    adds nothing, so the holes stay empty with either rule for filling.
    """
    polygon = orient(polygon)
    outside = [(x, y) for x, y, *_ in polygon.exterior.coords]
    points = list(outside)
    for hole in polygon.interiors:
        points += [(x, y) for x, y, *_ in hole.coords] + [outside[0]]
    return points


def corridor_colors(corridors):
    """A fill colour for each corridor, unlike its neighbours' if possible."""
    colors = []
    for corridor in corridors:
        palette = CIRCULAR_COLORS if corridor.circular else LINEAR_COLORS
        taken = {colors[n] for n in corridor.neighbours if n < len(colors)}
        colors.append(next((c for c in palette if c not in taken),
                           palette[len(colors) % len(palette)]))
    return colors


class Creases(NamedTuple):
    """The creases from compute_creases()."""
    skeleton: list  # the skeleton edges, as (a, b) pairs
    # The perpendiculars' parts on the paper, as (polyline, finished) pairs.
    perpendiculars: list
    # In mountain/valley mode, (a, b, "M" or "V") for each crease piece,
    # unless some perpendiculars don't finish or the creases can't fold flat;
    # otherwise None.
    folds: list | None
    errors: list  # (label, exception) pairs for the regions CGAL failed on
    unfolded: list  # the parts of perpendiculars the folds leave unfolded
    # The skeleton crease pieces in folds that fold against their default,
    # as (a, b) pairs.
    against_default: list
    # In the corridors and mountain/valley modes, the corridors in the plane.
    corridors: list


def compute_creases(polygons, mode, width, height, fold_every_crease=False):
    """Compute the skeleton, and the perpendiculars too for the modes using them.

    The paper is the width x height rectangle at the origin. Returns
    Creases. If CGAL fails on some region, there are no perpendiculars.
    The folds come from find_folds(), or with fold_every_crease, from
    folding every crease.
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
    folds, unfolded, against, corridors = None, [], [], []
    if mode in (FOLD_AND_CUT, CORRIDORS, MOUNTAIN_VALLEY) and not errors:
        cut_edges = [(poly[i - 1], poly[i]) for poly in polygons
                     for i in range(len(poly))]
        bounds = plane_bounds(polygons, width, height)
        finished, unfinished = fold_and_cut.perpendiculars(
            skeletons, cut_edges, bounds)
        perpendiculars = (
            [(p, True) for p in fold_and_cut.on_paper(finished, width, height)]
            + [(p, False)
               for p in fold_and_cut.on_paper(unfinished, width, height)])
        if mode in (CORRIDORS, MOUNTAIN_VALLEY):
            corridors = find_corridors(finished + unfinished, bounds)
        if mode == MOUNTAIN_VALLEY and not unfinished:
            defaults = fold_and_cut.skeleton_folds(skeletons)
            if fold_every_crease:
                folds = mountain_valley.assign(
                    polygons, edges + [p for p, _ in perpendiculars],
                    defaults, width, height)
            else:
                folds, unfolded = find_folds(polygons, edges, finished,
                                             corridors, defaults, width, height)
            if folds:
                against = mountain_valley.against_defaults(folds, defaults)
    return Creases(edges, perpendiculars, folds, errors, unfolded, against,
                   corridors)


def find_folds(polygons, skeleton, perpendiculars, corridors, defaults,
               width, height):
    """Mountain/valley folds, and the parts of perpendiculars left unfolded.

    The creases are the skeleton and the perpendiculars, which are in the
    plane, as are their corridors; defaults are the skeleton creases'
    default folds. The folds, which are None if nothing works, and the
    unfolded parts are on the paper.

    This first tries the book's folding: hang the shadow tree, and fold every
    skeleton crease the default way (see shadow_tree.py), trying each vertex
    to hang it from, starting with the ones leaving the least length of
    perpendiculars unfolded on the paper. If that doesn't fold flat, it folds
    every crease, and failing that, hangs the tree from the first vertex,
    either way keeping as many defaults as possible.
    """
    def paper(polylines):
        return fold_and_cut.on_paper(polylines, width, height)

    def length(polylines):
        return sum(math.dist(a, b) for p in polylines for a, b in zip(p, p[1:]))

    # Hanging the tree from each vertex, least unfolded on the paper first.
    splits = sorted((tuple(map(paper, split_perpendiculars(perpendiculars,
                                                           unfolded)))
                     for unfolded in hangings(corridors) or []),
                    key=lambda split: length(split[1]))
    for folded, unfolded in splits:
        folds = mountain_valley.assign(polygons, skeleton + folded, defaults,
                                       width, height, strict=True)
        if folds is not None:
            return folds, unfolded
    folds = mountain_valley.assign(polygons, skeleton + paper(perpendiculars),
                                   defaults, width, height)
    if folds is None and splits and splits[0][1]:
        folded, unfolded = splits[0]
        return mountain_valley.assign(polygons, skeleton + folded, defaults,
                                      width, height), unfolded
    return folds, []
