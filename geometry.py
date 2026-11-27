"""
Geometry of polygons with holes, and their straight skeletons.

A polygon is a list of (x, y) points. Several polygons are combined with the
even-odd rule: a polygon inside another one is a hole, a polygon inside a
hole is an island, and so on.
"""

import math
from itertools import combinations

from compas_cgal.straight_skeleton_2 import interior_straight_skeleton_with_holes
from shapely import LinearRing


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


# How far out the frame around everything is, in diagonals of the box
# holding the polygons and the canvas.
FRAME_MARGIN = 7


def bounding_box(polygons, width, height):
    """The box (x0, y0, x1, y1) holding the polygons and the canvas."""
    xs = [0, width] + [x for poly in polygons for x, _ in poly]
    ys = [0, height] + [y for poly in polygons for _, y in poly]
    return min(xs), min(ys), max(xs), max(ys)


def outside_frame(polygons, width, height):
    """A rectangle around the polygons, far enough out not to affect the view.

    The frame's own wavefront can only change the skeleton at points farther
    than (margin - d) / 2 from the polygons' bounding box, where d is that
    box's diagonal. A point within r of the box holding both the polygons and
    the canvas, with a diagonal D of at least d, is within r + D of the
    polygons' box. So with a margin of FRAME_MARGIN * D, the skeleton is
    exact within (FRAME_MARGIN - 3) / 2 * D of the box holding both, which
    plane_bounds() relies on.
    """
    x0, y0, x1, y1 = bounding_box(polygons, width, height)
    margin = FRAME_MARGIN * math.hypot(x1 - x0, y1 - y0)
    return [(x0 - margin, y0 - margin), (x1 + margin, y0 - margin),
            (x1 + margin, y1 + margin), (x0 - margin, y1 + margin)]


def plane_bounds(polygons, width, height):
    """A box (x0, y0, x1, y1) around the canvas standing in for the plane.

    The outside skeleton is exact in it: grown by (FRAME_MARGIN - 3) / 2 * D
    / sqrt(2) on each side, the box holding the polygons and the canvas,
    with diagonal D, keeps all its points within (FRAME_MARGIN - 3) / 2 * D
    of it (see outside_frame). The skeleton nodes, where wavefronts collide,
    are well within that: in the test scenes, at most two thirds of D out.
    So beyond this box there are only the unbounded skeleton faces of the
    edges of the polygons' convex hull, and the bisectors between them.
    """
    x0, y0, x1, y1 = bounding_box(polygons, width, height)
    reach = (FRAME_MARGIN - 3) / 2 * math.hypot(x1 - x0, y1 - y0)
    grow = reach / math.sqrt(2)
    return x0 - grow, y0 - grow, x1 + grow, y1 + grow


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
