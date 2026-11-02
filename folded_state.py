"""
Where the faces of a crease pattern land when the paper is folded flat.

fold_paper() splits the paper into the faces of the crease pattern and works
out where each face lands, ignoring the order of the layers: it walks from
face to face, reflecting across every crease and passing straight over cut
edges.
"""

import math
from collections import deque
from typing import NamedTuple

import numpy as np
from shapely import LineString, Point, STRtree, box, get_parts, polygonize
from shapely import unary_union
from shapely.geometry.polygon import orient

GRID = 1e-6  # the crease pattern is noded on a grid this fine
TOL = 1e-5


class Edge(NamedTuple):
    """An edge between two faces of the crease pattern."""
    a: tuple
    b: tuple
    left: int  # the face on the left of a -> b (in a frame with y up)
    right: int
    line: tuple  # the whole crease segment or cut edge the edge is part of
    cut: bool


def fold_paper(polygons, creases, width, height):
    """Fold the width x height paper along the creases (a list of polylines).

    Returns (faces, edges, placement, mismatched): the faces as polygons, the
    Edges between them, the isometry taking each face to where it lands as a
    3x3 matrix, and the edges whose two faces land in different places.
    """
    paper = box(0, 0, width, height)
    cut_edges = [(poly[i - 1], poly[i])
                 for poly in polygons for i in range(len(poly))]
    segments = [pair for crease in creases for pair in zip(crease, crease[1:])]
    lines = [LineString(s) for s in cut_edges + segments]
    noded = unary_union([paper.exterior] + [l.intersection(paper) for l in lines],
                        grid_size=GRID)
    # Oriented so that each face is on the left of its boundary.
    faces = [orient(f) for f in get_parts(polygonize(get_parts(noded)))]

    tree = STRtree(lines)

    def source(a, b):
        # The cut edge or crease segment an edge of a face is part of. Noding
        # can leave very short edges with imprecise directions, so this is
        # what to use for their direction.
        near = [k for k in tree.query(LineString((a, b)), predicate="dwithin",
                                      distance=TOL)
                if lines[k].distance(Point(a)) < TOL
                and lines[k].distance(Point(b)) < TOL]
        return max(near, key=lambda k: lines[k].length, default=None)

    sides = {}  # the faces on either side of each edge
    for i, face in enumerate(faces):
        for ring in [face.exterior, *face.interiors]:
            for a, b in zip(ring.coords, ring.coords[1:]):
                sides.setdefault(frozenset((a, b)), []).append((i, a, b))
    edges = []
    for found in sides.values():
        if len(found) != 2:
            continue  # on the edge of the paper
        (i, a, b), (j, _, _) = found
        k = source(a, b)
        if k is None:
            edges.append(Edge(a, b, i, j, (a, b), False))
        else:
            edges.append(Edge(a, b, i, j, tuple(lines[k].coords),
                              k < len(cut_edges)))

    # The isometry taking each face to where it lands, as a 3x3 matrix.
    neighbours = {}
    for e in edges:
        step = np.eye(3) if e.cut else reflection(*e.line)
        neighbours.setdefault(e.left, []).append((e.right, step, e))
        neighbours.setdefault(e.right, []).append((e.left, step, e))
    placement = {0: np.eye(3)}
    queue = deque([0])
    mismatched = set()
    while queue:
        i = queue.popleft()
        for j, step, e in neighbours.get(i, []):
            landing = placement[i] @ step
            if j not in placement:
                placement[j] = landing
                queue.append(j)
            elif not np.allclose(placement[j], landing, atol=GRID):
                mismatched.add(e)
    return faces, edges, placement, mismatched


def reflection(p, q):
    """The reflection in the line through p and q, as a 3x3 matrix."""
    ux, uy = np.subtract(q, p) / math.dist(p, q)
    m = np.eye(3)
    m[:2, :2] = [[2 * ux * ux - 1, 2 * ux * uy], [2 * ux * uy, 2 * uy * uy - 1]]
    m[:2, 2] = np.asarray(p) - m[:2, :2] @ np.asarray(p)
    return m
