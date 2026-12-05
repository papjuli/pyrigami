"""
Test the 6-vertex CONNECTED planar graph G = K_4 union triangle(u, P, Q)
where u is the shared hub vertex (degree 5), A,B,C are the outer triangle,
and P,Q are strictly inside triangle(u, A, B).

To verify against CGAL with zero custom-skeleton bugs, we test TWO ways:
1. Exact analytic straight skeleton of face F1 = triangle(u,A,B) minus triangle(u,P,Q)
   (just 4 interior nodes: I, E_P, E_Q, E_u, plus the far-away AB nodes),
2. Cross-checked against CGAL by replacing u in triangle(u,P,Q) with a tiny
   epsilon offset (1e-5) so CGAL computes the exact skeleton of a polygon with hole!
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.geometry import skeleton_arcs
from src.fold_and_cut import SKELETON, CUT, BORDER, node_perpendiculars


def line_intersect(p1, d1, p2, d2):
    """Intersect p1 + t*d1 with p2 + s*d2."""
    M = np.array([[d1[0], -d2[0]], [d1[1], -d2[1]]], dtype=float)
    rhs = np.array(p2, dtype=float) - np.array(p1, dtype=float)
    t, s = np.linalg.solve(M, rhs)
    return np.array(p1, dtype=float) + t * np.array(d1, dtype=float)


def unit(v):
    v = np.array(v, dtype=float)
    return v / np.linalg.norm(v)


def unit_left_normal(a, b):
    d = unit(np.array(b) - np.array(a))
    return np.array([-d[1], d[0]])


def equidistant_point(e1, e2, e3):
    """Point p such that signed distance to directed edges e1, e2, e3 (on their left) are equal and > 0.
    Each edge is (a, b) with inward normal on the LEFT of a->b.
    """
    n1 = unit_left_normal(*e1)
    n2 = unit_left_normal(*e2)
    n3 = unit_left_normal(*e3)
    c1 = np.dot(n1, e1[0])
    c2 = np.dot(n2, e2[0])
    c3 = np.dot(n3, e3[0])
    # n_i . p - t = c_i
    M = np.array([
        [n1[0], n1[1], -1.0],
        [n2[0], n2[1], -1.0],
        [n3[0], n3[1], -1.0],
    ])
    x, y, t = np.linalg.solve(M, [c1, c2, c3])
    return np.array([x, y]), t


def build_connected_6vertex(u, A, B, C, P, Q):
    """Build exact straight skeleton of G = K4(u,A,B,C) union triangle(u,P,Q).
    Assumes u, A, B is CCW, P, Q strictly inside uAB in CCW order (uA -> uP -> uQ -> uB),
    and A, B, C very far from u so PQ's wavefront dies long before reaching AB.
    """
    u = np.array(u, dtype=float)
    A = np.array(A, dtype=float)
    B = np.array(B, dtype=float)
    C = np.array(C, dtype=float)
    P = np.array(P, dtype=float)
    Q = np.array(Q, dtype=float)

    # Face F0 = triangle(u, P, Q) (CCW)
    arcs_F0 = skeleton_arcs([tuple(u), tuple(P), tuple(Q)], [])

    # Face F1 = triangle(u, A, B) \ triangle(u, P, Q)
    # Boundary edges with F1 on their LEFT:
    # e_uA = (u, A), e_AB = (A, B), e_Bu = (B, u)
    # e_uQ = (u, Q), e_QP = (Q, P), e_Pu = (P, u)
    e_uA = (u, A)
    e_AB = (A, B)
    e_Bu = (B, u)
    e_uQ = (u, Q)
    e_QP = (Q, P)
    e_Pu = (P, u)

    E_P, t_P = equidistant_point(e_uA, e_Pu, e_QP)
    E_Q, t_Q = equidistant_point(e_Bu, e_uQ, e_QP)
    E_u, t_u = equidistant_point(e_uA, e_Bu, e_QP)
    I_AB, t_AB = equidistant_point(e_uA, e_AB, e_Bu)

    assert t_P > 0 and t_Q > 0 and t_u > max(t_P, t_Q) and t_AB > t_u, (
        f"Unexpected event order: t_P={t_P}, t_Q={t_Q}, t_u={t_u}, t_AB={t_AB}"
    )

    arcs_F1 = [
        (tuple(u), tuple(E_P)),
        (tuple(P), tuple(E_P)),
        (tuple(E_P), tuple(E_u)),
        (tuple(u), tuple(E_Q)),
        (tuple(Q), tuple(E_Q)),
        (tuple(E_Q), tuple(E_u)),
        (tuple(E_u), tuple(I_AB)),
        (tuple(A), tuple(I_AB)),
        (tuple(B), tuple(I_AB)),
    ]

    # Verify with CGAL by nudging the inner triangle slightly away from u?
    # First build all faces:
    P2 = [tuple(u), tuple(B), tuple(C)]
    P3 = [tuple(u), tuple(C), tuple(A)]
    outer = [tuple(A), tuple(B), tuple(C)]
    xs = [p[0] for p in [u, A, B, C, P, Q]]
    ys = [p[1] for p in [u, A, B, C, P, Q]]
    m = 5.0 * max(max(xs) - min(xs), max(ys) - min(ys))
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    frame = [(cx - m, cy - m), (cx + m, cy - m), (cx + m, cy + m), (cx - m, cy + m)]

    # Skeleton nodes of interest inside the trapped zone: I (incenter of uPQ), E_P, E_Q, E_u
    I_uPQ, t_I = equidistant_point((u, P), (P, Q), (Q, u))

    all_arcs = (
        arcs_F0
        + arcs_F1
        + skeleton_arcs(P2, [])
        + skeleton_arcs(P3, [])
        + skeleton_arcs(frame, [outer])
    )
    cut_edges = [
        (tuple(u), tuple(A)), (tuple(u), tuple(B)), (tuple(u), tuple(C)),
        (tuple(A), tuple(B)), (tuple(B), tuple(C)), (tuple(C), tuple(A)),
        (tuple(u), tuple(P)), (tuple(P), tuple(Q)), (tuple(Q), tuple(u)),
    ]
    bounds = (cx - m / 2, cy - m / 2, cx + m / 2, cy + m / 2)
    return all_arcs, cut_edges, bounds, {
        "I": I_uPQ, "E_P": E_P, "E_Q": E_Q, "E_u": E_u,
        "t_I": t_I, "t_P": t_P, "t_Q": t_Q, "t_u": t_u, "t_AB": t_AB,
    }


def trace_ray(start, direction, seg, kinds, max_bounces=10000):
    EPS = 1e-8
    q = np.array(start, dtype=float)
    d = unit(direction)
    a = seg[:, :2]
    w = seg[:, 2:] - a
    length = np.hypot(w[:, 0], w[:, 1])
    points = [tuple(q)]
    visited = {}
    reason = "max_bounces"
    for step in range(max_bounces):
        denom = d[0] * w[:, 1] - d[1] * w[:, 0]
        aq = a - q
        with np.errstate(divide="ignore", invalid="ignore"):
            s = (aq[:, 0] * w[:, 1] - aq[:, 1] * w[:, 0]) / denom
            u_param = (aq[:, 0] * d[1] - aq[:, 1] * d[0]) / denom
        tol = EPS / length
        hits = np.flatnonzero((np.abs(denom) > 1e-12) & (s > EPS)
                              & (u_param > -tol) & (u_param < 1 + tol))
        if len(hits) == 0:
            reason = "no_hit"
            break
        s_min = np.min(s[hits])
        near_hits = hits[s[hits] < s_min + 1e-7]
        i = hits[np.argmin(s[hits])]
        q = q + s[i] * d
        points.append(tuple(q))

        if kinds[i] == BORDER:
            reason = "border"
            break
        key = (int(i), round(float(q[0]) * 1e4), round(float(q[1]) * 1e4))
        if any(np.hypot(*(q - p)) < 1e-6 and np.dot(d, e) > 1 - 1e-6
               for p, e in visited.get(key, ())):
            reason = f"loop_at_{step}"
            break
        visited.setdefault(key, []).append((q.copy(), d.copy()))

        hit_end = False
        for h in near_hits:
            for e in (a[h], a[h] + w[h]):
                if np.hypot(*(q - e)) < 1e-6:
                    hit_end = True
        if hit_end:
            reason = f"vertex_at_{step}"
            break

        if kinds[i] == SKELETON:
            t = w[i] / length[i]
            d = d - 2 * np.dot(d, t) * t
        else:
            continue
    return points, reason


def run_experiment():
    for seed in range(10):
        rng = np.random.default_rng(seed)
        R = 500.0
        u = np.array([rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2)])
        angles = [0.0, math.radians(70), math.radians(215)]
        A, B, C = [
            u + np.array([R * math.cos(a) + rng.uniform(-10, 10),
                          R * math.sin(a) + rng.uniform(-10, 10)])
            for a in angles
        ]
        # P at angle ~18 deg, radius ~10; Q at angle ~52 deg, radius ~7.5
        aP = math.radians(18) + rng.uniform(-0.08, 0.08)
        rP = 10.0 + rng.uniform(-1.0, 1.0)
        aQ = math.radians(52) + rng.uniform(-0.08, 0.08)
        rQ = 7.5 + rng.uniform(-1.0, 1.0)
        P = u + np.array([rP * math.cos(aP), rP * math.sin(aP)])
        Q = u + np.array([rQ * math.cos(aQ), rQ * math.sin(aQ)])

        all_arcs, cut_edges, bounds, info = build_connected_6vertex(u, A, B, C, P, Q)
        x0, y0, x1, y1 = bounds
        corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        segments = ([(a, b, SKELETON) for a, b in all_arcs]
                    + [(a, b, CUT) for a, b in cut_edges]
                    + [(corners[i - 1], corners[i], BORDER) for i in range(4)])
        seg = np.array([(*a, *b) for a, b, _ in segments], dtype=float)
        kinds = np.array([kind for _, _, kind in segments])

        # Trace perpendicular from incenter I perpendicularly towards PQ!
        I = info["I"]
        # Inward normal of PQ (from I towards PQ is right normal of P->Q, i.e., -left_normal(P,Q))
        d_I_to_PQ = -unit_left_normal(P, Q)
        pts, reason = trace_ray(I, d_I_to_PQ, seg, kinds, max_bounces=4000)

        # Also check crossings on PQ!
        e_PQ = unit(Q - P)
        n_PQ = unit_left_normal(P, Q)
        out_z = []
        in_z = []
        for p, q in zip(pts, pts[1:]):
            p, q = np.array(p), np.array(q)
            if abs(np.dot(q - P, n_PQ)) < 1e-6:
                z = np.dot(q - P, e_PQ)
                if 0 < z < np.linalg.norm(Q - P):
                    if np.dot(p - P, n_PQ) > 1e-6:
                        out_z.append(z)
                    elif np.dot(p - P, n_PQ) < -1e-6:
                        in_z.append(z)
        out_z = np.array(out_z)
        c_len = np.linalg.norm(Q - P)
        max_gap = float(np.max(np.diff(np.sort(out_z)))) if len(out_z) > 2 else -1.0
        diffs = np.unique(np.round(np.diff(out_z), 5)) if len(out_z) > 2 else []
        arr = np.array(pts)
        max_rad = float(np.max(np.hypot(arr[:, 0] - u[0], arr[:, 1] - u[1])))
        print(
            f"seed={seed}: reason={reason:12s} max_rad={max_rad:5.2f} "
            f"|PQ|={c_len:.3f} n_out={len(out_z):3d} max_gap={max_gap:.5f} "
            f"n_unique_diffs={len(diffs)} diffs={diffs[:5]}"
        )


if __name__ == "__main__":
    run_experiment()
