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
from shapely import (LineString, STRtree, box, distance, get_parts, length,
                     points, polygonize, unary_union)
from shapely.geometry.polygon import orient

GRID = 1e-6  # the crease pattern is noded on a grid this fine
TOL = 1e-5
SHORT = 1e-4  # shorter edges are noding noise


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

    sides = {}  # the faces on either side of each edge
    for i, face in enumerate(faces):
        for ring in [face.exterior, *face.interiors]:
            for a, b in zip(ring.coords, ring.coords[1:]):
                sides.setdefault(frozenset((a, b)), []).append((i, a, b))
    # The others are on the edge of the paper.
    shared = [found for found in sides.values() if len(found) == 2]
    edges = []
    for ((i, a, b), (j, _, _)), k in zip(
            shared, sources([(a, b) for (_, a, b), _ in shared], lines)):
        if k < 0:
            edges.append(Edge(a, b, i, j, (a, b), False))
        else:
            edges.append(Edge(a, b, i, j, tuple(lines[k].coords),
                              k < len(cut_edges)))

    # The isometry taking each face to where it lands, as a 3x3 matrix.
    # Where creases nearly meet, noding can leave edges so short that more
    # than one crease segment passes through both their ends, and the one
    # sources() picks may be the wrong one. So this walks across the longer
    # edges, and only crosses the short ones to reach faces that nothing
    # else does.
    steps = np.array([np.eye(3) if e.cut else reflection(*e.line)
                      for e in edges]).reshape(-1, 3, 3)
    short = [math.dist(e.a, e.b) < SHORT for e in edges]
    neighbours = {}
    for k, e in enumerate(edges):
        neighbours.setdefault(e.left, []).append((e.right, k))
        neighbours.setdefault(e.right, []).append((e.left, k))
    placement = {0: np.eye(3)}
    queue, later = deque([0]), deque()
    while queue or later:
        if not queue:
            i, j, k = later.popleft()
            if j not in placement:
                placement[j] = placement[i] @ steps[k]
                queue.append(j)
            continue
        i = queue.popleft()
        for j, k in neighbours.get(i, []):
            if short[k]:
                later.append((i, j, k))
            elif j not in placement:
                placement[j] = placement[i] @ steps[k]
                queue.append(j)

    # The faces on the two sides of each long edge should land in the same
    # place.
    checked = [k for k, e in enumerate(edges) if not short[k]
               and e.left in placement and e.right in placement]
    left = np.array([placement[edges[k].left] for k in checked]).reshape(-1, 3, 3)
    right = np.array([placement[edges[k].right] for k in checked]).reshape(-1, 3, 3)
    apart = ~np.isclose(left @ steps[checked], right, atol=GRID).all(axis=(1, 2))
    mismatched = {edges[k] for k in np.array(checked, dtype=int)[apart]}
    return faces, edges, placement, mismatched


def sources(pairs, lines):
    """For each (a, b) pair of points, the index of the longest of lines,
    LineStrings, that passes within TOL of both of them, or -1 if none does.

    Noding moves points onto the grid, which makes the directions of short
    edges imprecise, so the crease segment or cut edge an edge is part of
    is what to use for its direction.
    """
    result = np.full(len(pairs), -1)
    if len(pairs) == 0 or len(lines) == 0:
        return result
    pairs = np.asarray(pairs, dtype=float).reshape(-1, 2, 2)
    geoms = np.array(lines, dtype=object)
    # A line near both ends is near the middle too, and looking for lines
    # near a point is quicker.
    found, near = STRtree(geoms).query(points(pairs.mean(axis=1)),
                                       predicate="dwithin", distance=TOL)
    on = ((distance(points(pairs[found, 0]), geoms[near]) < TOL)
          & (distance(points(pairs[found, 1]), geoms[near]) < TOL))
    found, near = found[on], near[on]
    # The longest last for each pair, so that it wins.
    order = np.lexsort((length(geoms[near]), found))
    found, near = found[order], near[order]
    last = np.append(found[1:] != found[:-1], True)
    result[found[last]] = near[last]
    return result


def reflection(p, q):
    """The reflection in the line through p and q, as a 3x3 matrix."""
    ux, uy = np.subtract(q, p) / math.dist(p, q)
    m = np.eye(3)
    m[:2, :2] = [[2 * ux * ux - 1, 2 * ux * uy], [2 * ux * uy, 2 * uy * uy - 1]]
    m[:2, 2] = np.asarray(p) - m[:2, :2] @ np.asarray(p)
    return m
