"""
Mountain and valley folds for a fold-and-cut crease pattern.

Whether a crease is a mountain or a valley fold depends on how the layers of
the folded paper are stacked. assign() looks for a stacking: for every two
faces of the crease pattern that overlap once folded, which one is on top.
For the paper to fold flat without passing through itself, these choices
must satisfy the following.

  * Transitivity among the faces stacked at any one spot.
  * A crease running through a face can't have that face between its two
    sides (taco-tortilla).
  * Two creases folded onto the same line from the same side can't interleave
    (taco-taco).
  * Two sheets crossing a line unfolded, as the paper does at cut edges, are
    in the same order on both sides of it (tortilla-tortilla).

They become clauses for a SAT solver. The straight skeleton method has a
default assignment for the skeleton creases (fold_and_cut.skeleton_folds).
The book's folding, which hangs the shadow tree, keeps all of them (see
shadow_tree.py), so assign() can require them when looking for it.
Otherwise, as when every perpendicular has to be folded or there are
circular corridors, they can need exceptions, and the RC2 MaxSAT solver
looks for a valid stacking that keeps as many of them as possible. The folds
are then read off the stacking.
"""

from itertools import combinations, product

import numpy as np
from pysat.examples.rc2 import RC2
from pysat.formula import WCNF
from shapely import (LineString, Point, STRtree, get_parts, polygonize,
                     unary_union)
from shapely.affinity import affine_transform

from .folded_state import GRID, TOL, fold_paper

MIN_AREA = 1e-3  # overlaps of faces smaller than this are noise
INSET = 1e-4  # a crease must run this far inside a face to cross it...
MIN_CROSSING = 1e-3  # ...for at least this long
MIN_OVERLAP = 1e-4  # creases folded onto the same line overlap at least this


def assign(polygons, creases, defaults, width, height, strict=False):
    """Mountain/valley folds for the creases, or None if they can't fold flat.

    `creases` is a list of polylines, and `defaults` maps skeleton segments,
    as frozensets of their endpoints, to their default fold, "M" or "V".
    With strict, the skeleton segments must fold that way; otherwise as many
    of them as possible do. Returns an (a, b, fold) triple for each crease
    piece between two vertices of the crease pattern.
    """
    faces, edges, placement, mismatched = fold_paper(polygons, creases,
                                                     width, height)
    if mismatched or len(placement) < len(faces):
        return None
    folded = [affine_transform(face, matrix_params(placement[i]))
              for i, face in enumerate(faces)]
    # Whether each face lands with the side facing the viewer still up.
    up = [np.linalg.det(placement[i][:2, :2]) > 0 for i in range(len(faces))]

    variables = {}
    wcnf = WCNF()

    def above(p, q):
        """The literal saying that face p lies above face q."""
        v = variables.setdefault((min(p, q), max(p, q)), len(variables) + 1)
        return v if p < q else -v

    def even(*literals):
        """Require an even number of the literals to be true."""
        for values in product((False, True), repeat=len(literals)):
            if sum(values) % 2:
                wcnf.append([-l if v else l for l, v in zip(literals, values)])

    # Transitivity, in each cell of the overlay of the folded faces.
    noded = unary_union([f.boundary for f in folded], grid_size=GRID)
    tree = STRtree(folded)
    triples = set()
    for cell in get_parts(polygonize(get_parts(noded))):
        if cell.area > MIN_AREA:
            stack = sorted(int(k) for k in tree.query(cell.point_on_surface(),
                                                      predicate="within"))
            triples.update(combinations(stack, 3))
    for a, b, c in triples:
        cycle = [above(a, b), above(b, c), above(c, a)]
        wcnf.append(cycle)
        wcnf.append([-l for l in cycle])

    creased, flat = [], []
    for e in edges:
        (flat if e.cut else creased).append((e, *folded_line(e, placement)))

    # Taco-tortilla.
    insets = [f.buffer(-INSET) for f in folded]
    inset_tree = STRtree(insets)
    for e, direction, normal, offset, start, end, _ in creased:
        segment = LineString([direction * start + normal * offset,
                              direction * end + normal * offset])
        for g in inset_tree.query(segment):
            if (g not in (e.left, e.right)
                    and segment.intersection(insets[g]).length > MIN_CROSSING):
                even(above(e.left, g), above(e.right, g))

    # Taco-taco and tortilla-tortilla.
    for group in (creased, flat):
        for (e1, d1, _, o1, s1, t1, side1), (e2, d2, _, o2, s2, t2, side2) \
                in combinations(group, 2):
            if (abs(d1[0] * d2[1] - d1[1] * d2[0]) > 1e-9 or abs(o1 - o2) > TOL
                    or min(t1, t2) - max(s1, s2) < MIN_OVERLAP):
                continue
            if not e1.cut:
                if side1 == side2 and len({e1.left, e1.right, e2.left, e2.right}) == 4:
                    even(above(e1.left, e2.left), above(e1.right, e2.left),
                         above(e1.left, e2.right), above(e1.right, e2.right))
            else:
                # Match up the faces on the same side of the line.
                f1, g1 = (e1.left, e1.right)[::side1]
                f2, g2 = (e2.left, e2.right)[::side2]
                if f1 != f2 and g1 != g2:
                    even(above(f1, f2), above(g1, g2))

    # A valley fold brings the sides facing the viewer together: the right
    # face lands above the left one if the left one is face up.
    for e, *_ in creased:
        fold = defaults.get(frozenset(e.line))
        if fold:
            lit = above(e.right, e.left)
            wcnf.append([lit if up[e.left] == (fold == "V") else -lit],
                        weight=None if strict else 1)

    with RC2(wcnf) as rc2:
        model = rc2.compute()
    if model is None:
        return None
    true = {lit for lit in model if lit > 0}
    folds = []
    for e, *_ in creased:
        lit = above(e.right, e.left)
        right_above = (abs(lit) in true) == (lit > 0)
        folds.append((e.a, e.b, "V" if up[e.left] == right_above else "M"))
    return folds


def against_defaults(folds, defaults):
    """The crease pieces in folds, as (a, b) pairs, that are part of a
    skeleton segment with a default and fold the other way."""
    segments = [tuple(key) for key in defaults]
    lines = [LineString(segment) for segment in segments]
    tree = STRtree(lines)
    against = []
    for a, b, fold in folds:
        on = [k for k in tree.query(LineString((a, b)), predicate="dwithin",
                                    distance=TOL)
              if lines[k].distance(Point(a)) < TOL
              and lines[k].distance(Point(b)) < TOL]
        if on and defaults[frozenset(segments[on[0]])] != fold:
            against.append((a, b))
    return against


def folded_line(e, placement):
    """Where an edge lands: (direction, normal, offset, start, end, side).

    The line it lands on is the points p with normal . p = offset, and it
    covers start <= direction . p <= end. Side is 1 if the edge's left face
    lands on the side the normal points to, otherwise -1.
    """
    m = placement[e.left]
    p, q = (m[:2, :2] @ x + m[:2, 2] for x in np.asarray(e.line, dtype=float))
    direction = (q - p) / np.hypot(*(q - p))
    if direction[0] < -1e-9 or (abs(direction[0]) <= 1e-9 and direction[1] < 0):
        direction = -direction
    normal = np.array([-direction[1], direction[0]])
    a, b = (m[:2, :2] @ x + m[:2, 2] for x in np.asarray((e.a, e.b), dtype=float))
    start, end = sorted((float(direction @ a), float(direction @ b)))
    # The left face is on the left of a -> b on the paper.
    left = m[:2, :2] @ np.array([-(e.b[1] - e.a[1]), e.b[0] - e.a[0]])
    side = 1 if normal @ left > 0 else -1
    return direction, normal, float(normal @ p), start, end, side


def matrix_params(m):
    """A 3x3 matrix as parameters for shapely's affine_transform."""
    return [m[0, 0], m[0, 1], m[1, 0], m[1, 1], m[0, 2], m[1, 2]]
