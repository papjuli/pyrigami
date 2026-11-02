"""
Check that a fold-and-cut crease pattern does what it should.

folding_problems() folds the paper along the creases, ignoring the order of
the layers: it splits the paper into the faces of the crease pattern and
works out where each face lands, walking from face to face, reflecting across
every crease and passing straight over cut edges. The pattern works if every
face lands in a single place, the cut edges all land on one line, and no
other part of the paper reaches that line, so a cut along it cuts exactly
the cut edges.

kawasaki_problems() checks the local condition for folding flat at each
crease vertex: an even number of creases, with alternate angles between them
adding up to 180 degrees. Folding consistently implies it, but it shows where
things go wrong.

Both return a list of problem descriptions, which is empty if all is well.
"""

import math
from collections import deque

import numpy as np
from shapely import LineString, Point, STRtree, box, get_parts, polygonize
from shapely import unary_union

GRID = 1e-6  # the crease pattern is noded on a grid this fine
TOL = 1e-5
SHORT = 1e-4  # shorter crease pieces are noding noise
ANGLE_TOL = 1e-4


def folding_problems(polygons, creases, width, height):
    """Fold the width x height paper along the creases (a list of polylines)."""
    paper = box(0, 0, width, height)
    cuts = unary_union([LineString((poly[i - 1], poly[i]))
                        for poly in polygons for i in range(len(poly))])
    segments = crease_segments(creases)
    lines = unary_union([paper.exterior, cuts.intersection(paper)]
                        + [s.intersection(paper) for s in segments],
                        grid_size=GRID)
    faces = list(get_parts(polygonize(get_parts(lines))))

    face_edges = []
    sides = {}  # the faces on either side of each edge
    for i, face in enumerate(faces):
        edges = [(a, b) for ring in [face.exterior, *face.interiors]
                 for a, b in zip(ring.coords, ring.coords[1:])]
        face_edges.append(edges)
        for a, b in edges:
            sides.setdefault(frozenset((a, b)), []).append(i)

    tree = STRtree(segments)

    def crease_through(a, b):
        # Noding can leave very short edges with imprecise directions, so
        # reflect in the crease segment the edge came from instead.
        near = [k for k in tree.query(LineString((a, b)), predicate="dwithin",
                                      distance=TOL)
                if segments[k].distance(Point(a)) < TOL
                and segments[k].distance(Point(b)) < TOL]
        if not near:
            return a, b
        return segments[max(near, key=lambda k: segments[k].length)].coords

    # The isometry taking each face to where it lands, as a 3x3 matrix.
    placement = {0: np.eye(3)}
    queue = deque([0])
    mismatched = set()
    while queue:
        i = queue.popleft()
        for a, b in face_edges[i]:
            middle = Point((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if cuts.distance(middle) < TOL:
                landing = placement[i]
            else:
                landing = placement[i] @ reflection(*crease_through(a, b))
            for j in sides[frozenset((a, b))]:
                if j == i:
                    continue
                if j not in placement:
                    placement[j] = landing
                    queue.append(j)
                elif not np.allclose(placement[j], landing, atol=GRID):
                    mismatched.add(frozenset((a, b)))

    problems = []
    if len(placement) < len(faces):
        problems.append(f"{len(faces) - len(placement)} face(s) can't be "
                        "reached from the others")
    if mismatched:
        problems.append(f"the faces on the two sides of {len(mismatched)} "
                        "crease edge(s) land in different places")

    # Fit a line to where the cut edges land.
    vertices = [(i, p, cuts.distance(Point(p)) < TOL)
                for i, face in enumerate(faces) if i in placement
                for p in face.exterior.coords[:-1]]
    landed = {(i, p): (placement[i] @ (p[0], p[1], 1))[:2]
              for i, p, _ in vertices}
    on_cut = np.array([landed[i, p] for i, p, cut in vertices if cut])
    centre = on_cut.mean(axis=0)
    normal = np.linalg.svd(on_cut - centre)[2][-1]
    offset = {key: np.dot(q - centre, normal) for key, q in landed.items()}
    worst = max(abs(offset[i, p]) for i, p, cut in vertices if cut)
    if worst > TOL:
        problems.append(f"the cut edges land up to {worst:.2g} away from "
                        "a common line")

    touching = [p for i, p, cut in vertices if not cut
                and abs(offset[i, p]) < TOL]
    if touching:
        x, y = touching[0]
        problems.append(f"{len(touching)} crease vertex/vertices land on "
                        f"the cut line, e.g. ({x:.1f}, {y:.1f})")
    crossing = [faces[i] for i in placement
                if max(offset[i, p] for p in faces[i].exterior.coords[:-1]) > TOL
                and min(offset[i, p] for p in faces[i].exterior.coords[:-1]) < -TOL]
    if crossing:
        x, y = crossing[0].representative_point().coords[0]
        problems.append(f"{len(crossing)} face(s) land across the cut line, "
                        f"e.g. the one at ({x:.1f}, {y:.1f})")
    return problems


def kawasaki_problems(creases, width, height):
    """Check Kawasaki's condition at the crease vertices inside the paper."""
    paper = box(0, 0, width, height)
    inside = box(TOL, TOL, width - TOL, height - TOL)
    lines = unary_union([s.intersection(paper) for s in crease_segments(creases)],
                        grid_size=GRID)
    directions = {}  # vertex -> directions of the creases leaving it
    for line in get_parts(lines):
        for a, b in zip(line.coords, line.coords[1:]):
            if math.dist(a, b) < SHORT:
                continue
            for p, q in ((a, b), (b, a)):
                vertex = (round(p[0], 4), round(p[1], 4))
                angle = math.atan2(q[1] - p[1], q[0] - p[0])
                directions.setdefault(vertex, set()).add(round(angle, 6))

    problems = []
    for (x, y), angles in directions.items():
        if not inside.contains(Point(x, y)):
            continue
        angles = sorted(angles)
        n = len(angles)
        if n % 2:
            problems.append(f"{n} creases meet at ({x:.1f}, {y:.1f})")
            continue
        gaps = [(angles[(i + 1) % n] - angles[i]) % (2 * math.pi)
                for i in range(n)]
        alternating = sum(gaps[0::2]) - sum(gaps[1::2])
        if abs(alternating) > ANGLE_TOL:
            problems.append(f"alternate angles at ({x:.1f}, {y:.1f}) differ "
                            f"by {math.degrees(alternating):.2g} degrees")
    return problems


def crease_segments(creases):
    return [LineString(pair) for crease in creases
            for pair in zip(crease, crease[1:])]


def reflection(p, q):
    """The reflection in the line through p and q, as a 3x3 matrix."""
    ux, uy = np.subtract(q, p) / math.dist(p, q)
    m = np.eye(3)
    m[:2, :2] = [[2 * ux * ux - 1, 2 * ux * uy], [2 * ux * uy, 2 * uy * uy - 1]]
    m[:2, 2] = np.asarray(p) - m[:2, :2] @ np.asarray(p)
    return m
