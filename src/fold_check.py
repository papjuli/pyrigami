"""
Check that a fold-and-cut crease pattern does what it should.

folding_problems() folds the paper along the creases, ignoring the order of
the layers (see folded_state.py). The pattern works if every face lands in a
single place, the cut edges all land on one line, and no other part of the
paper reaches that line, so a cut along it cuts exactly the cut edges.

kawasaki_problems() checks the local condition for folding flat at each
crease vertex: an even number of creases, with alternate angles between them
adding up to 180 degrees. Folding consistently implies it, but it shows where
things go wrong.

mountain_valley_problems() checks that the creases around each vertex fold
flat with their mountain/valley assignment.

All of them return a list of problem descriptions, which is empty if all is
well.
"""

import math

import numpy as np
from shapely import (LineString, Point, box, distance, get_coordinates,
                     get_parts, points, unary_union)

from .folded_state import GRID, SHORT, TOL, fold_paper, sources

ANGLE_TOL = 1e-4


def folding_problems(polygons, creases, width, height):
    """Fold the width x height paper along the creases (a list of polylines)."""
    faces, _, placement, mismatched = fold_paper(polygons, creases,
                                                 width, height)
    cuts = unary_union([LineString((poly[i - 1], poly[i]))
                        for poly in polygons for i in range(len(poly))])

    problems = []
    if len(placement) < len(faces):
        problems.append(f"{len(faces) - len(placement)} face(s) can't be "
                        "reached from the others")
    if mismatched:
        problems.append(f"the faces on the two sides of {len(mismatched)} "
                        "crease edge(s) land in different places")

    # Fit a line to where the cut edges land.
    corners = [(i, p) for i, face in enumerate(faces) if i in placement
               for p in face.exterior.coords[:-1]]
    cut = distance(cuts, points([p for _, p in corners])) < TOL
    vertices = [(i, p, bool(c)) for (i, p), c in zip(corners, cut)]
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
    segments = crease_segments(creases)
    lines = unary_union([s.intersection(paper) for s in segments],
                        grid_size=GRID)
    # The pieces between the vertices, as (a, b) pairs.
    coords, part = get_coordinates(get_parts(lines), return_index=True)
    same = part[1:] == part[:-1]
    pieces = np.stack([coords[:-1][same], coords[1:][same]], axis=1)
    pieces = pieces[np.hypot(*(pieces[:, 1] - pieces[:, 0]).T) >= SHORT]
    d = piece_directions(pieces, segments)
    leaving = np.concatenate([d, -d])
    angles = np.round(np.arctan2(leaving[:, 1], leaving[:, 0]), 6)
    vertices = np.round(np.concatenate([pieces[:, 0], pieces[:, 1]]), 4)
    directions = {}  # vertex -> directions of the creases leaving it
    for vertex, angle in zip(map(tuple, vertices.tolist()), angles.tolist()):
        directions.setdefault(vertex, set()).add(angle)

    problems = []
    for (x, y), angles in directions.items():
        if not (TOL < x < width - TOL and TOL < y < height - TOL):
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


def mountain_valley_problems(folds, width, height):
    """Check the folds, (a, b, "M" or "V") triples, around each vertex."""
    inside = box(TOL, TOL, width - TOL, height - TOL)
    around = {}  # vertex -> (direction, fold) for the creases leaving it
    for a, b, fold in folds:
        if math.dist(a, b) < SHORT:
            continue
        for p, q in ((a, b), (b, a)):
            vertex = (round(p[0], 4), round(p[1], 4))
            angle = math.atan2(q[1] - p[1], q[0] - p[0])
            around.setdefault(vertex, []).append((angle, fold))

    problems = []
    for (x, y), creases in around.items():
        creases.sort()
        if inside.contains(Point(x, y)) and not folds_flat(creases):
            problems.append(f"the creases at ({x:.1f}, {y:.1f}), "
                            f"{''.join(fold for _, fold in creases)}, "
                            "don't fold flat")
    return problems


def folds_flat(creases):
    """Whether creases around a vertex, as sorted (direction, fold) pairs,
    fold flat.

    A smallest angle between a mountain and a valley fold can be crimped,
    leaving one crease with the two neighbouring angles merged, without
    changing whether the vertex folds flat. Crimping must end with two
    creases of the same kind, with equal angles between them.
    """
    folds = [fold for _, fold in creases]
    angles = [(creases[(i + 1) % len(creases)][0] - creases[i][0]) % (2 * math.pi)
              for i in range(len(creases))]
    while len(folds) > 2:
        smallest = min(angles)
        i = next((i for i in range(len(folds)) if angles[i] < smallest + ANGLE_TOL
                  and folds[i] != folds[(i + 1) % len(folds)]), None)
        if i is None:
            return False
        # Rotate the crimped angle, between folds 1 and 2, to index 1.
        folds = folds[i - 1:] + folds[:i - 1]
        angles = angles[i - 1:] + angles[:i - 1]
        folds = [folds[0]] + folds[3:]
        angles = [angles[0] - angles[1] + angles[2]] + angles[3:]
    return (len(folds) == 2 and folds[0] == folds[1]
            and abs(angles[0] - angles[1]) < ANGLE_TOL)


def crease_segments(creases):
    return [LineString(pair) for crease in creases
            for pair in zip(crease, crease[1:])]


def piece_directions(pieces, segments):
    """The direction of each piece of the noded creases, given as (a, b)
    pairs or an n x 2 x 2 array, as unit vectors (dx, dy) from a to b, in an
    n x 2 array.

    Noding moves the pieces' ends onto the grid, which makes the directions
    of short pieces imprecise. So, as folded_state.fold_paper() does, this
    takes the direction of the longest crease segment, a LineString in
    segments, that the piece is part of.
    """
    pieces = np.asarray(pieces, dtype=float).reshape(-1, 2, 2)
    if len(pieces) == 0:
        return np.empty((0, 2))
    own = pieces[:, 1] - pieces[:, 0]
    k = sources(pieces, segments)
    ends = get_coordinates(segments).reshape(-1, 2, 2)[k]
    u = ends[:, 1] - ends[:, 0]
    u[(u * own).sum(axis=1) < 0] *= -1
    d = np.where((k >= 0)[:, None], u, own)
    return d / np.hypot(d[:, 0], d[:, 1])[:, None]
