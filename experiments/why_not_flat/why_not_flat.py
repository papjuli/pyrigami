"""
Explain why a scene's creases have no mountain/valley assignment.

mountain_valley.assign() returns None when no stacking of the folded faces
satisfies its hard constraints. This rebuilds those constraints with a label
on each one, and checks that they are exactly the ones assign() used. Then it
finds a minimal set of them that already contradict each other, and checks
each constraint in that set against the folded faces directly, so that a bug
in how the solver sets up its constraints would show up as a mismatch.
Optionally, it draws the faces and creases involved as an SVG.

Run from the repository root, with the name of a scene in
src/test_fold_and_cut.py:

    python experiments/why_not_flat/why_not_flat.py "random 5" --svg conflict.svg
"""

import argparse
import math
import sys
from collections import Counter
from itertools import combinations, product
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np
from pysat.solvers import Solver
from shapely import LineString, STRtree, get_parts, polygonize, unary_union
from shapely.affinity import affine_transform

from src import mountain_valley
from src.app import MOUNTAIN_VALLEY, compute_creases
from src.folded_state import GRID, TOL, fold_paper
from src.mountain_valley import (INSET, MIN_AREA, MIN_CROSSING, MIN_OVERLAP,
                                 folded_line, matrix_params)
from src.test_fold_and_cut import HEIGHT, SCENES, WIDTH

TRANSITIVITY = "transitivity"
TACO_TORTILLA = "taco-tortilla"
TACO_TACO = "taco-taco"
TORTILLA_TORTILLA = "tortilla-tortilla"
COLORS = {TACO_TORTILLA: "#d23", TACO_TACO: "#1f5fd0",
          TORTILLA_TORTILLA: "#8a2be2"}


class Constraint(NamedTuple):
    kind: str
    edges: tuple  # the Edges it is about
    faces: tuple  # the faces it is about, other than the edges' own
    # The overlap length, crossing length or, for transitivity, the square
    # root of the cell area behind it: how far it is from rounding noise.
    size: float
    clauses: list


def assign_inputs(polygons):
    """Compute the scene's creases, capturing what assign() gets and builds
    when every crease is folded.

    Returns (args, wcnf, folds): assign()'s arguments, the formula it hands
    to the MaxSAT solver, and its result. args is None if assign() wasn't
    called, because some perpendiculars don't finish.
    """
    captured = {}
    assign, rc2 = mountain_valley.assign, mountain_valley.RC2

    def spy_assign(*args):
        captured["args"] = args
        return assign(*args)

    def spy_rc2(wcnf, *args, **kwargs):
        captured["wcnf"] = wcnf
        return rc2(wcnf, *args, **kwargs)

    mountain_valley.assign, mountain_valley.RC2 = spy_assign, spy_rc2
    try:
        folds = compute_creases(polygons, MOUNTAIN_VALLEY, WIDTH, HEIGHT,
                                fold_every_crease=True).folds
    finally:
        mountain_valley.assign, mountain_valley.RC2 = assign, rc2
    return captured.get("args"), captured.get("wcnf"), folds


def build_constraints(edges, placement, folded):
    """assign()'s hard constraints, labelled, in the order it makes them.

    Returns (constraints, number of variables). The variables are numbered
    in the same order as in assign(), so the clauses can be compared.
    """
    variables = {}

    def above(p, q):
        v = variables.setdefault((min(p, q), max(p, q)), len(variables) + 1)
        return v if p < q else -v

    def even(*literals):
        return [[-l if v else l for l, v in zip(literals, values)]
                for values in product((False, True), repeat=len(literals))
                if sum(values) % 2]

    constraints = []

    noded = unary_union([f.boundary for f in folded], grid_size=GRID)
    tree = STRtree(folded)
    triples = set()
    cell_area = {}
    for cell in get_parts(polygonize(get_parts(noded))):
        if cell.area > MIN_AREA:
            stack = sorted(int(k) for k in tree.query(cell.point_on_surface(),
                                                      predicate="within"))
            for triple in combinations(stack, 3):
                triples.add(triple)
                cell_area.setdefault(triple, cell.area)
    for a, b, c in triples:
        cycle = [above(a, b), above(b, c), above(c, a)]
        constraints.append(Constraint(TRANSITIVITY, (), (a, b, c),
                                      math.sqrt(cell_area[a, b, c]),
                                      [cycle, [-l for l in cycle]]))

    creased, flat = [], []
    for e in edges:
        (flat if e.cut else creased).append((e, *folded_line(e, placement)))

    insets = [f.buffer(-INSET) for f in folded]
    inset_tree = STRtree(insets)
    for e, direction, normal, offset, start, end, _ in creased:
        segment = LineString([direction * start + normal * offset,
                              direction * end + normal * offset])
        for g in inset_tree.query(segment):
            g = int(g)
            crossing = segment.intersection(insets[g]).length
            if g not in (e.left, e.right) and crossing > MIN_CROSSING:
                constraints.append(Constraint(
                    TACO_TORTILLA, (e,), (g,), crossing,
                    even(above(e.left, g), above(e.right, g))))

    for group in (creased, flat):
        for (e1, d1, _, o1, s1, t1, side1), (e2, d2, _, o2, s2, t2, side2) \
                in combinations(group, 2):
            overlap = min(t1, t2) - max(s1, s2)
            if (abs(d1[0] * d2[1] - d1[1] * d2[0]) > 1e-9 or abs(o1 - o2) > TOL
                    or overlap < MIN_OVERLAP):
                continue
            if not e1.cut:
                if (side1 == side2
                        and len({e1.left, e1.right, e2.left, e2.right}) == 4):
                    constraints.append(Constraint(
                        TACO_TACO, (e1, e2), (), overlap,
                        even(above(e1.left, e2.left), above(e1.right, e2.left),
                             above(e1.left, e2.right),
                             above(e1.right, e2.right))))
            else:
                f1, g1 = (e1.left, e1.right)[::side1]
                f2, g2 = (e2.left, e2.right)[::side2]
                if f1 != f2 and g1 != g2:
                    constraints.append(Constraint(
                        TORTILLA_TORTILLA, (e1, e2), (), overlap,
                        even(above(f1, f2), above(g1, g2))))
    return constraints, len(variables)


def minimal_conflict(constraints, n_variables):
    """A minimal set of the constraints that can't all hold, or None.

    Of all such sets, it picks one made of big constraints, which can't be
    blamed on rounding: the constraints at least as big as its smallest one
    already conflict, but the bigger ones alone don't.
    """
    selector = {k: n_variables + 1 + k for k in range(len(constraints))}
    constraint_of = {s: k for k, s in selector.items()}
    by_size = sorted(selector, key=lambda k: constraints[k].size)
    with Solver(name="cadical153") as solver:
        for k, constraint in enumerate(constraints):
            for clause in constraint.clauses:
                solver.add_clause(clause + [-selector[k]])

        def core(ks):
            """The constraints of a conflict among ks, or None, by size."""
            if solver.solve(assumptions=[selector[k] for k in ks]):
                return None
            unsat_core = solver.get_core()
            assert unsat_core is not None  # solve() failed under assumptions
            return sorted((constraint_of[s] for s in unsat_core),
                          key=lambda k: constraints[k].size)

        if core(by_size) is None:
            return None
        # Find the most small constraints that can be left out.
        lo, hi = 0, len(by_size)  # by_size[lo:] conflicts, by_size[hi:] not
        while hi - lo > 1:
            mid = (lo + hi) // 2
            lo, hi = (mid, hi) if core(by_size[mid:]) else (lo, mid)
        found = core(by_size[lo:])
        assert found is not None  # by_size[lo:] conflicts
        # Drop the constraints one by one, smallest first, keeping those the
        # conflict needs. Those stay at the front, as each smaller core has
        # to contain them too.
        i = 0
        while i < len(found):
            smaller = core(found[:i] + found[i + 1:])
            if smaller is None:
                i += 1
            else:
                found = smaller
    return [constraints[k] for k in found]


def matches_geometry(constraint, placement, folded):
    """Whether the folded faces really are arranged as the constraint says.

    This works out the sides from where the faces land, rather than from
    folded_line()'s bookkeeping, which the solver relies on.
    """
    def land(e):
        m = placement[e.left]
        return [m[:2, :2] @ np.asarray(p, dtype=float) + m[:2, 2]
                for p in (e.a, e.b)]

    def side(face, p, q):
        """The side of the line pq the face lands on, next to segment pq."""
        near = folded[face].intersection(LineString([p, q]).buffer(1e-2))
        c = np.asarray(near.centroid.coords[0])
        return np.sign((q[0] - p[0]) * (c[1] - p[1])
                       - (q[1] - p[1]) * (c[0] - p[0]))

    def on_line(e, p, q):
        u = (q - p) / np.linalg.norm(q - p)
        return all(abs(u[0] * (x[1] - p[1]) - u[1] * (x[0] - p[0])) < TOL
                   for x in land(e))

    if constraint.kind == TRANSITIVITY:
        a, b, c = (folded[f] for f in constraint.faces)
        return a.intersection(b).intersection(c).area > 0
    if constraint.kind == TACO_TORTILLA:
        (e,), (g,) = constraint.edges, constraint.faces
        p, q = land(e)
        return (side(e.left, p, q) == side(e.right, p, q) != 0
                and folded[g].intersection(LineString([p, q])).length > 0
                and folded[g].intersection(folded[e.left]).area > 0
                and folded[g].intersection(folded[e.right]).area > 0)
    e1, e2 = constraint.edges
    p, q = land(e1)
    if not on_line(e2, p, q):
        return False
    s = {f: side(f, p, q) for f in (e1.left, e1.right, e2.left, e2.right)}
    if constraint.kind == TACO_TACO:
        return len(set(s.values())) == 1 and 0 not in s.values()
    # Tortilla-tortilla: the solver pairs up the faces on the same side.
    f1, g1 = (e1.left, e1.right)[::folded_line(e1, placement)[-1]]
    f2, g2 = (e2.left, e2.right)[::folded_line(e2, placement)[-1]]
    return s[f1] == s[f2] == -s[g1] == -s[g2] != 0


def write_svg(path, conflict, faces, creases, polygons):
    edge_faces = {f for c in conflict for e in c.edges for f in (e.left, e.right)}
    other_faces = {f for c in conflict for f in c.faces}

    def points(coords):
        return " ".join(f"{x:.3f},{y:.3f}" for x, y in coords)

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" '
           f'viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}">',
           f'<rect width="{WIDTH}" height="{HEIGHT}" fill="white"/>']
    for i, face in enumerate(faces):
        if i in edge_faces or i in other_faces:
            fill = ("#9fd1ff" if i in edge_faces and i in other_faces
                    else "#bfe3c3" if i in edge_faces else "#ffd27a")
            out.append(f'<polygon points="{points(face.exterior.coords)}" '
                       f'fill="{fill}"/>')
    for crease in creases:
        out.append(f'<polyline points="{points(crease)}" fill="none" '
                   'stroke="#aaa" stroke-width="0.5"/>')
    for poly in polygons:
        out.append(f'<polygon points="{points(poly)}" fill="none" '
                   'stroke="black" stroke-width="1.5"/>')
    for c in conflict:
        for e in c.edges:
            out.append(f'<line x1="{e.a[0]}" y1="{e.a[1]}" x2="{e.b[0]}" '
                       f'y2="{e.b[1]}" stroke="{COLORS[c.kind]}" '
                       'stroke-width="2.5"/>')
    legend = [(COLORS[k], f"{k} edge") for k in COLORS] + [
        ("#bfe3c3", "face next to one of those edges"),
        ("#ffd27a", "face crossing a taco-tortilla crease"),
        ("#9fd1ff", "face that is both")]
    for i, (color, text) in enumerate(legend):
        y = 16 + 16 * i
        out.append(f'<rect x="8" y="{y - 9}" width="18" height="10" '
                   f'fill="{color}"/>')
        out.append(f'<text x="32" y="{y}" font-family="sans-serif" '
                   f'font-size="11">{text}</text>')
    out.append("</svg>")
    with open(path, "w") as f:
        f.write("\n".join(out) + "\n")


def main():
    assert __doc__ is not None
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scene", nargs="?", default="random 5",
                        help="a scene in test_fold_and_cut.SCENES")
    parser.add_argument("--svg", help="draw the conflict into this SVG file")
    parser.add_argument("--list", action="store_true",
                        help="list every constraint in the conflict")
    args = parser.parse_args()

    polygons = SCENES[args.scene]
    inputs, wcnf, folds = assign_inputs(polygons)
    if inputs is None:
        sys.exit("Some perpendiculars don't finish, so there are no folds "
                 "to assign.")
    if folds is not None:
        sys.exit("These creases fold flat; there is no conflict to explain.")
    polygons, creases, _, width, height = inputs
    faces, edges, placement, mismatched = fold_paper(polygons, creases,
                                                     width, height)
    if mismatched or len(placement) < len(faces):
        sys.exit("The faces don't land consistently, so assign() gives up "
                 "before setting up any constraints.")
    folded = [affine_transform(f, matrix_params(placement[i]))
              for i, f in enumerate(faces)]

    constraints, n_variables = build_constraints(edges, placement, folded)
    ours = sorted(sorted(c) for con in constraints for c in con.clauses)
    if wcnf is None or ours != sorted(sorted(c) for c in wcnf.hard):
        sys.exit("The rebuilt constraints differ from assign()'s: update "
                 "build_constraints() to match src/mountain_valley.py.")
    print(f"{len(faces)} faces, {len(constraints)} hard constraints, the same "
          "as assign()'s.")

    conflict = minimal_conflict(constraints, n_variables)
    if conflict is None:
        sys.exit("The hard constraints can all hold, so assign() failed "
                 "for some other reason.")
    kinds = Counter(c.kind for c in conflict)
    print(f"A minimal conflicting set has {len(conflict)} constraints: "
          + ", ".join(f"{n} {kind}" for kind, n in kinds.most_common()) + ".")
    cutoff = max(math.sqrt(MIN_AREA), MIN_CROSSING, MIN_OVERLAP)
    print(f"Their sizes go from {min(c.size for c in conflict):.3g} to "
          f"{max(c.size for c in conflict):.3g}, and the constraints at least "
          "as big as the smallest one already conflict (the solver's cutoffs "
          f"are at most {cutoff:.3g}).")
    if TRANSITIVITY not in kinds:
        print("All of them are parity constraints, so following them around "
              "makes some face both above and below another one.")
    wrong = [c for c in conflict if not matches_geometry(c, placement, folded)]
    print(f"{len(conflict) - len(wrong)} of {len(conflict)} match where the "
          "faces land.")

    if args.list or wrong:
        for c in conflict:
            mark = "  MISMATCH" if c in wrong else ""
            where = "; ".join(f"edge {tuple(round(x, 1) for x in e.a)}-"
                              f"{tuple(round(x, 1) for x in e.b)}"
                              for e in c.edges)
            others = f"; faces {c.faces}" if c.faces else ""
            print(f"  {c.kind} ({c.size:.3g}): {where}{others}{mark}")
    if args.svg:
        write_svg(args.svg, conflict, faces, creases, polygons)
        print(f"Drew the conflict into {args.svg}.")


if __name__ == "__main__":
    main()
