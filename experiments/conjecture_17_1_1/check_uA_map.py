"""
Test the exact first-return map on spoke uA (going CCW) on the interval (x_u, s')
for G_1 = K_4(u, A, B, C) union triangle(u, P, Q)!
Also check why seed=0 hit border!
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from test_connected_6v import build_connected_6vertex, trace_ray, unit, unit_left_normal, line_intersect
from src.fold_and_cut import SKELETON, CUT, BORDER


def check_uA_return_map(seed, R=1000.0):
    rng = np.random.default_rng(seed)
    u = np.array([rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2)])
    angles = [0.0, math.radians(70), math.radians(215)]
    A, B, C = [
        u + np.array([R * math.cos(a) + rng.uniform(-10, 10),
                      R * math.sin(a) + rng.uniform(-10, 10)])
        for a in angles
    ]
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

    Pp = line_intersect(u, A - u, P, Q - P)
    Qp = line_intersect(u, B - u, P, Q - P)
    p, q, c = np.linalg.norm(P - u), np.linalg.norm(Q - u), np.linalg.norm(Q - P)
    pp, qp, cp = np.linalg.norm(Pp - u), np.linalg.norm(Qp - u), np.linalg.norm(Qp - Pp)
    dP, dQ = np.linalg.norm(P - Pp), np.linalg.norm(Qp - Q)

    x_u = (p + q - c) / 2
    s_P = (pp + p + dP) / 2
    s_Q = (qp + q + dQ) / 2
    sp = (pp + qp + cp) / 2
    a = sp - s_Q  # == s_P - x_u
    b = sp - s_P  # == s_Q - x_u

    e_uA = unit(A - u)
    n_uA = unit_left_normal(u, A)  # CCW normal of uA

    print(f"\n=== Seed {seed}: x_u={x_u:.5f}, s_Q={s_Q:.5f}, s_P={s_P:.5f}, sp={sp:.5f} | a={a:.5f}, b={b:.5f} ===")
    print(f"  Compare: 2*b={2*b:.5f}, 2*a={2*a:.5f}, |u-E_u|={np.linalg.norm(info['E_u']-u):.3f}")
    # Check why seed 0 escaped! Check incenter distances of uBC and uCA!
    for name, X, Y in [("uBC", B, C), ("uCA", C, A), ("uAB", A, B)]:
        # Tangent length from u to incircle of triangle uXY
        ux = np.linalg.norm(X - u)
        uy = np.linalg.norm(Y - u)
        xy = np.linalg.norm(Y - X)
        xu_tri = (ux + uy - xy) / 2
        print(f"  incircle tangent from u in {name}: {xu_tri:.3f} (need > sp={sp:.3f})")

    # Probe 1-step map from uA going CCW (+n_uA) to next crossing of uA (either CCW or CW)
    rs = np.linspace(x_u + 0.01 * (sp - x_u), sp - 0.01 * (sp - x_u), 80)
    print("  1-step uA(CCW) -> next uA (CCW or CW):")
    prev_sig = None
    for r in rs:
        st = u + r * e_uA + 1e-6 * n_uA
        pts, reason = trace_ray(st, n_uA, seg, kinds, max_bounces=30)
        found = False
        for pa, pb in zip(pts, pts[1:]):
            pa, pb = np.array(pa), np.array(pb)
            if abs(np.dot(pb - u, n_uA)) < 1e-6:
                r2 = np.dot(pb - u, e_uA)
                if r2 > 0:
                    side = "CCW" if np.dot(pa - u, n_uA) < 0 else "CW"
                    slope = +1 if side == "CCW" else -1
                    val = round(r2 - slope * r, 5)
                    sig = (side, slope, val)
                    if sig != prev_sig:
                        print(f"    r ~ {r:.5f}: next={side:3s}, r' = {slope:+d}*r + ({val:+.6f})")
                        prev_sig = sig
                    found = True
                    break
        if not found:
            sig = ("ESC", 0, reason)
            if sig != prev_sig:
                print(f"    r ~ {r:.5f}: {reason}")
                prev_sig = sig

    # Probe first-return map uA(CCW) -> uA(CCW)!
    print("  First-return map uA(CCW) -> uA(CCW):")
    prev = None
    for r in rs:
        st = u + r * e_uA + 1e-6 * n_uA
        pts, reason = trace_ray(st, n_uA, seg, kinds, max_bounces=80)
        found = False
        for pa, pb in zip(pts, pts[1:]):
            pa, pb = np.array(pa), np.array(pb)
            if abs(np.dot(pb - u, n_uA)) < 1e-6 and np.dot(pa - u, n_uA) < -1e-6:
                r2 = np.dot(pb - u, e_uA)
                if r2 > 0:
                    d = round(r2 - r, 5)
                    if d != prev:
                        print(f"    r ~ {r:.5f}: r' = r + ({d:+.6f})")
                        prev = d
                    found = True
                    break
        if not found:
            if prev != "ESC":
                print(f"    r ~ {r:.5f}: ESC ({reason})")
                prev = "ESC"


if __name__ == "__main__":
    for s in (0, 2, 3):
        check_uA_return_map(s)
