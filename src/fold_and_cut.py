"""
Perpendicular creases of the straight skeleton method for fold-and-cut.

In the method of Demaine, Demaine and Lubiw, the crease pattern consists of
the straight skeleton of the cut lines (inside and outside) plus
perpendiculars. From every skeleton node, a perpendicular runs towards the
cut edge of each skeleton face around the node. It passes straight through
cut edges and is mirrored in every skeleton edge it meets, which keeps it
perpendicular to the cut edge of the face it is in. It ends when it goes off
to infinity or runs into another skeleton node. A perpendicular can also
keep bouncing around forever, and then the method fails.

The perpendiculars are traced in the plane, not just on the paper: from
every skeleton node in a box standing in for the plane
(geometry.plane_bounds), until they leave it. Beyond the box, they go
straight off to infinity. Some leave the paper and come back onto it, and
the corridors (corridors.py) need them all.

The method also gives a default mountain/valley assignment for the skeleton
creases (skeleton_folds); see mountain_valley.py for the rest.
"""

import math

import numpy as np
from shapely import LineString, Polygon, box, get_parts, polygonize
from shapely.geometry.polygon import orient

MAX_BOUNCES = 300
EPS = 1e-6

CUT, SKELETON, BORDER = 0, 1, 2


def perpendiculars(regions, cut_edges, bounds):
    """Trace the perpendicular creases in the box bounds, (x0, y0, x1, y1).

    `regions` holds an (arcs, contours, inside) triple for each region the
    skeleton was computed for: its skeleton arcs, its outer boundary and
    holes, and whether it is inside the polygons.

    Returns (finished, unfinished) lists of polylines: perpendiculars that end
    properly, and ones still bouncing around after MAX_BOUNCES.
    """
    x0, y0, x1, y1 = bounds
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    segments = ([(a, b, SKELETON) for arcs, _, _ in regions for a, b in arcs]
                + [(a, b, CUT) for a, b in cut_edges]
                + [(corners[i - 1], corners[i], BORDER) for i in range(4)])
    seg = np.array([(*a, *b) for a, b, _ in segments], dtype=float)
    kinds = np.array([kind for _, _, kind in segments])
    bisectors = vertex_bisectors(cut_edges)

    finished, unfinished = [], []
    for start, direction in node_perpendiculars(regions, bounds):
        path, done = trace(start, direction, seg, kinds, bisectors)
        if not done:
            unfinished.append(path)
        elif not any(is_reversed(path, other) for other in finished):
            # A perpendicular running from one node to another is traced from
            # both ends; keep only one of them.
            finished.append(path)
    return finished, unfinished


def is_reversed(path, other):
    return (len(path) == len(other)
            and all(math.dist(p, q) < EPS for p, q in zip(path, reversed(other))))


def vertex_bisectors(cut_edges):
    """Map each polygon vertex to a unit vector along its angle bisector.

    The bisectors inside and outside the polygon lie on the same line.
    """
    neighbours = {}
    for a, b in cut_edges:
        neighbours.setdefault(a, []).append(b)
        neighbours.setdefault(b, []).append(a)
    bisectors = {}
    for v, (p, q) in neighbours.items():
        u1 = np.subtract(p, v) / math.dist(p, v)
        u2 = np.subtract(q, v) / math.dist(q, v)
        b = u1 + u2
        if np.hypot(*b) < EPS:  # straight angle: perpendicular to the edges
            b = np.array([-u1[1], u1[0]])
        bisectors[(float(v[0]), float(v[1]))] = b / np.hypot(*b)
    return bisectors


def on_paper(polylines, width, height):
    """The parts of the polylines on the width x height paper at the origin."""
    paper = box(0, 0, width, height)
    parts = []
    for polyline in polylines:
        for part in get_parts(LineString(polyline).intersection(paper)):
            if part.geom_type == "LineString" and part.length > EPS:
                parts.append([(float(x), float(y)) for x, y in part.coords])
    return parts


def node_perpendiculars(regions, bounds):
    """Yield (node, direction) for each perpendicular leaving a node in bounds.

    Perpendiculars that would leave their face right away are skipped: they
    come in pairs around a skeleton edge, and leaving both out keeps the
    creases around the node flat-foldable.
    """
    for arcs, contours, _ in regions:
        for ring, edge in skeleton_faces(arcs, contours):
            n = len(ring)
            for j, v in enumerate(ring):
                if v in edge or not (bounds[0] < v[0] < bounds[2]
                                     and bounds[1] < v[1] < bounds[3]):
                    continue
                direction = towards_line(v, edge)
                if direction and inside_corner(direction, v, ring[(j + 1) % n],
                                               ring[j - 1]):
                    yield v, direction


def skeleton_faces(arcs, contours):
    """Yield (ring, edge) for each face of a region's skeleton.

    The ring goes around the face with positive signed area, so the face is on
    the left of each of its edges, and edge is its cut edge, directed along
    the ring.
    """
    contour_edges = {frozenset((c[i - 1], c[i]))
                     for c in contours for i in range(len(c))}
    lines = [LineString(arc) for arc in arcs]
    lines += [LineString(edge) for edge in contour_edges]
    for face in polygonize(lines).geoms:
        assert isinstance(face, Polygon)
        ring = list(orient(face).exterior.coords)[:-1]
        edges = [(ring[i - 1], ring[i]) for i in range(len(ring))
                 if frozenset((ring[i - 1], ring[i])) in contour_edges]
        # Every skeleton face has exactly one contour edge; this skips the
        # insides of the holes, which polygonize returns as faces too.
        if len(edges) == 1:
            yield ring, edges[0]


def skeleton_folds(regions):
    """The default mountain/valley assignment of the skeleton arcs.

    Following Demaine, Demaine and Lubiw, an arc is convex if the faces on its
    two sides meet in a ridge of the roof rising from every cut edge at the
    same slope, and reflex if they meet in a valley; between two cut edges on
    the same line it counts as reflex. Inside the polygons convex arcs are
    mountain folds and reflex arcs valley folds, outside it's the other way
    round. `regions` is as for perpendiculars().

    Returns {frozenset(arc): "M" or "V"}.
    """
    folds = {}
    for arcs, contours, inside in regions:
        arc_keys = {frozenset(arc) for arc in arcs}
        sides = {}  # arc -> (cut edge, arc) as seen from each of its faces
        for ring, edge in skeleton_faces(arcs, contours):
            for a, b in zip(ring, ring[1:] + ring[:1]):
                if frozenset((a, b)) in arc_keys:
                    sides.setdefault(frozenset((a, b)), []).append((edge, (a, b)))
        for key, found in sides.items():
            if len(found) != 2:
                continue
            (edge1, arc), (edge2, _) = found
            # The roof over a face rises from its cut edge along the edge's
            # left normal. The faces meet in a ridge if, on the first face's
            # side of the arc, the first face's roof is the lower one.
            rise = np.subtract(left_normal(*edge1), left_normal(*edge2))
            convex = np.dot(rise, left_normal(*arc)) < -EPS
            folds[key] = "M" if convex == inside else "V"
    return folds


def left_normal(a, b):
    """Unit normal on the left of the direction from a to b."""
    dx, dy = np.subtract(b, a) / math.dist(a, b)
    return np.array([-dy, dx])


def towards_line(point, edge):
    """Unit vector from a point perpendicularly towards the line of an edge."""
    (ax, ay), (bx, by) = edge
    wx, wy = bx - ax, by - ay
    k = ((point[0] - ax) * wx + (point[1] - ay) * wy) / (wx * wx + wy * wy)
    dx, dy = ax + k * wx - point[0], ay + k * wy - point[1]
    length = math.hypot(dx, dy)
    return (dx / length, dy / length) if length > EPS else None


def inside_corner(direction, corner, next_point, prev_point):
    """Whether a direction points strictly into a CCW polygon at a corner."""
    start = math.atan2(next_point[1] - corner[1], next_point[0] - corner[0])
    span = (math.atan2(prev_point[1] - corner[1], prev_point[0] - corner[0])
            - start) % (2 * math.pi)
    offset = (math.atan2(direction[1], direction[0]) - start) % (2 * math.pi)
    return 1e-9 < offset < span - 1e-9


def trace(start, direction, seg, kinds, bisectors):
    """Follow a perpendicular from a node; returns (points, finished)."""
    q = np.array(start, dtype=float)
    d = np.array(direction, dtype=float)
    a = seg[:, :2]
    w = seg[:, 2:] - a
    length = np.hypot(w[:, 0], w[:, 1])
    points = [tuple(q)]
    visited = []
    for _ in range(MAX_BOUNCES):
        # Intersect the ray q + s*d with every segment a + u*w.
        denom = d[0] * w[:, 1] - d[1] * w[:, 0]
        aq = a - q
        with np.errstate(divide="ignore", invalid="ignore"):
            s = (aq[:, 0] * w[:, 1] - aq[:, 1] * w[:, 0]) / denom
            u = (aq[:, 0] * d[1] - aq[:, 1] * d[0]) / denom
        tol = EPS / length
        hits = np.flatnonzero((np.abs(denom) > 1e-12) & (s > EPS)
                              & (u > -tol) & (u < 1 + tol))
        if len(hits) == 0:
            return points, False
        i = hits[np.argmin(s[hits])]
        q = q + s[i] * d
        points.append(tuple(q))

        if kinds[i] == BORDER:
            return points, True
        if any(j == i and np.hypot(*(q - p)) < EPS and np.dot(d, e) > 1 - EPS
               for j, p, e in visited):
            # Came back to where it has been: a closed loop.
            return points, True
        visited.append((i, q, d))

        end = next((e for e in (a[i], a[i] + w[i]) if np.hypot(*(q - e)) < EPS),
                   None)
        if end is not None:
            t = bisectors.get((float(end[0]), float(end[1])))
            if t is None:
                # Ran into a skeleton node: it continues as that node's own
                # perpendicular.
                return points, True
            # Hit a polygon vertex exactly. Passing just beside it, it would
            # be mirrored in the bisector there, so do that.
            q = end
            points[-1] = tuple(q)
        elif kinds[i] == SKELETON:
            t = w[i] / length[i]
        else:
            continue  # crossing a cut edge: carry straight on
        # Mirror in the skeleton edge or bisector: flip the component along it.
        d = d - 2 * np.dot(d, t) * t
    return points, False
