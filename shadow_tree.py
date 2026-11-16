"""
The shadow tree of the straight skeleton method, and the folding it gives.

Geometric Folding Algorithms (Demaine and O'Rourke, Section 17.1.5) folds the
crease pattern flat when all its corridors are linear (see corridors.py).
Each corridor folds by itself into an accordion, which lies in a strip
between the lines its walls fold onto. Seen along the strips, the accordions
form the shadow tree. It has a vertex for each connected component of
perpendiculars, a segment for each corridor with two walls, joining the
components of its walls, and a ray for each corridor with one wall. Any flat
folding of the shadow tree onto a line gives a flat folding of the crease
pattern (Lemma 17.1.4). Where two corridors meet along a perpendicular, they
go the same way along the line if the perpendicular is folded, and opposite
ways if it is left unfolded.

The tree folds flat by hanging it from any vertex (Lemma 17.1.5). At every
other vertex, the corridor leading up then goes one way and all the others go
the other way. So the perpendiculars to leave unfolded are the walls of the
corridors leading up, at their lower ends, except where such a corridor is
on both sides of a perpendicular sticking into it. All the other
perpendiculars are folded.

In this folding, every perpendicular switches between mountain and valley at
each skeleton crease it crosses, so the skeleton creases don't switch there.
Each accordion zigzags between tops and bottoms at its skeleton creases, and
a skeleton crease is a top or a bottom in every corridor it crosses. So when
all the accordions fold the same way, tops one way and bottoms the other,
each skeleton crease folds as fold_and_cut.skeleton_folds() says along its
whole length. The solver in mountain_valley.py then finds the stacking of
the layers, and with it which way each perpendicular starts.

Here the corridors are the ones on the paper, though, and the crease pattern
differs from the book's: perpendiculars only start from skeleton nodes on
the paper, and some are left out in pairs (see fold_and_cut.py). So on the
paper this folding doesn't always work, and which vertex the tree hangs from
can matter.
"""

import math
from collections import deque

from shapely import LineString, Point, unary_union

# How far from a wall a perpendicular running along it can be: the walls'
# corners are on a 1e-6 grid.
TOL = 1e-5


def shadow_tree(corridors):
    """The shadow tree's vertices and segments, or None if there's no tree.

    The vertices are the components of perpendiculars, as numbered in the
    corridors' walls, and the segments are the indices of the corridors with
    two walls. The rays, the corridors with one wall, hang from their vertex
    however the tree hangs, so they aren't needed. There is no tree if a
    corridor is circular or has more than two walls, or if the segments
    don't join the vertices up into a tree.
    """
    vertices = {wall.component for c in corridors for wall in c.walls}
    segments = []
    for k, corridor in enumerate(corridors):
        if corridor.circular or len(corridor.walls) > 2:
            return None
        if len(corridor.walls) == 2:
            segments.append(k)
    if vertices and len(segments) != len(vertices) - 1:
        return None
    # With one segment fewer than vertices, it's a tree if it's connected.
    parent = {v: v for v in vertices}

    def find(v):
        while parent[v] != v:
            v = parent[v]
        return v

    for k in segments:
        a, b = (find(wall.component) for wall in corridors[k].walls)
        if a == b:
            return None
        parent[a] = b
    return vertices, segments


def hangings(corridors):
    """The ways to hang the shadow tree, as the wall segments each leaves
    unfolded.

    There is one for each vertex to hang it from, starting with the ones
    leaving the least length of perpendiculars unfolded. Each is a list of
    (a, b) segments. Returns None if the corridors don't form a shadow tree.
    """
    tree = shadow_tree(corridors)
    if tree is None:
        return None
    vertices, segments = tree
    if not vertices:
        return [[]]  # no perpendiculars to leave unfolded
    return sorted((hang(corridors, segments, v) for v in sorted(vertices)),
                  key=lambda unfolded: sum(math.dist(a, b)
                                           for a, b in unfolded))


def hang(corridors, segments, root):
    """The wall segments between the corridors leading up and the others,
    hanging the tree with the given segments from root."""
    below = {}  # vertex -> the walls at the other ends of its segments
    for k in segments:
        a, b = corridors[k].walls
        below.setdefault(a.component, []).append(b)
        below.setdefault(b.component, []).append(a)
    unfolded = []
    seen = {root}
    queue = deque([root])
    while queue:
        for wall in below.get(queue.popleft(), []):
            if wall.component not in seen:
                seen.add(wall.component)
                unfolded += one_sided(wall)
                queue.append(wall.component)
    return unfolded


def one_sided(wall):
    """The segments of a wall with its corridor on one side only.

    A perpendicular sticking into the corridor is part of its wall both ways,
    with the corridor on both sides.
    """
    segments = list(zip(wall.points, wall.points[1:]))
    both_ways = set(segments) & {(b, a) for a, b in segments}
    return [s for s in segments if s not in both_ways]


def split_perpendiculars(perpendiculars, unfolded):
    """Split the perpendiculars into the parts to fold and the parts to leave
    unfolded, which run along the unfolded segments.

    The perpendiculars are polylines, and so are the parts, in
    (folded, unfolded) lists. The segments come from walls, whose corners are
    where perpendiculars bend, meet or end, so each segment of a
    perpendicular is either along one of them or not at all.
    """
    along = unary_union([LineString(s) for s in unfolded])
    folded, flat = [], []
    for polyline in perpendiculars:
        runs = []  # (whether along an unfolded segment, points)
        for a, b in zip(polyline, polyline[1:]):
            middle = Point((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            on = not along.is_empty and along.distance(middle) < TOL
            if runs and runs[-1][0] == on:
                runs[-1][1].append(b)
            else:
                runs.append((on, [a, b]))
        for on, points in runs:
            (flat if on else folded).append(points)
    return folded, flat
