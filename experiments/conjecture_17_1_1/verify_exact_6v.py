"""
Verify the exact closed-form straight skeleton and exact closed-form 1D return map
for G_1 = K_4(u, A, B, C) union triangle(u, P, Q).

Also cross-check the straight skeleton of face F1 against CGAL by shrinking
triangle(u, P, Q) slightly away from u by eps -> 0!
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.geometry import skeleton_arcs
from test_connected_6v import build_connected_6vertex, trace_ray, unit, unit_left_normal, line_intersect
from src.fold_and_cut import SKELETON, CUT, BORDER


def verify_skeleton_against_cgal():
    """Verify our 4-vertex analytic skeleton of F1 matches CGAL as hole approaches u."""
    print("=== Cross-checking F1 skeleton against CGAL (eps -> 0) ===")
    rng = np.random.default_rng(42)
    R = 500.0
    u = np.array([0.1, -0.05])
    angles = [0.0, math.radians(70), math.radians(215)]
    A, B, C = [u + np.array([R * math.cos(a), R * math.sin(a)]) for a in angles]
    P = u + np.array([10.0 * math.cos(math.radians(18)), 10.0 * math.sin(math.radians(18))])
    Q = u + np.array([7.5 * math.cos(math.radians(52)), 7.5 * math.sin(math.radians(52))])

    _, _, _, info = build_connected_6vertex(u, A, B, C, P, Q)

    for eps in [1e-2, 1e-4, 1e-6]:
        # Move u of the hole slightly along the bisector of uPQ
        bis = unit(unit(P - u) + unit(Q - u))
        u_eps = u + eps * bis
        H = [tuple(u_eps), tuple(P), tuple(Q)]
        arcs = skeleton_arcs([tuple(u), tuple(A), tuple(B)], [H])
        verts = list({v for arc in arcs for v in arc})
        errs = {}
        for name in ("E_P", "E_Q", "E_u"):
            pt = info[name]
            d = min(math.dist(pt, v) for v in verts)
            errs[name] = d
        print(f"  eps={eps:.0e}: max dist to CGAL nodes: "
              + ", ".join(f"{k}={v:.2e}" for k, v in errs.items()))


def analyze_exact_return_map(seed=2):
    """Print the exact piecewise formula of the first-return map on PQ (going outside),
    and compare against analytic triangle geometry quantities!
    """
    rng = np.random.default_rng(seed)
    R = 500.0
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

    # Compute P' = line(PQ) intersect ray(uA), Q' = line(PQ) intersect ray(uB)
    Pp = line_intersect(u, A - u, P, Q - P)
    Qp = line_intersect(u, B - u, P, Q - P)

    # Triangle uPQ side lengths
    p = np.linalg.norm(P - u)
    q = np.linalg.norm(Q - u)
    c = np.linalg.norm(Q - P)
    x_u = (p + q - c) / 2
    x_P = (p + c - q) / 2
    x_Q = (q + c - p) / 2

    # Triangle uP'Q' side lengths
    pp = np.linalg.norm(Pp - u)
    qp = np.linalg.norm(Qp - u)
    cp = np.linalg.norm(Qp - Pp)
    sp = (pp + qp + cp) / 2

    # Triangle uP'P and uQ'Q
    dP = np.linalg.norm(P - Pp)
    dQ = np.linalg.norm(Qp - Q)
    s_P = (pp + p + dP) / 2
    s_Q = (qp + q + dQ) / 2

    # Projections of I, E_P, E_Q, E_u onto line PQ (measured from P towards Q)
    e_PQ = unit(Q - P)
    n_PQ = unit_left_normal(P, Q)  # points INTO triangle uPQ (towards u)
    z_I = np.dot(info["I"] - P, e_PQ)
    z_EP = np.dot(info["E_P"] - P, e_PQ)
    z_EQ = np.dot(info["E_Q"] - P, e_PQ)
    z_Eu = np.dot(info["E_u"] - P, e_PQ)

    print(f"\n=== Seed {seed} Analytic Geometry ===")
    print(f"p={p:.6f}, q={q:.6f}, c={c:.6f}")
    print(f"x_u={x_u:.6f}, x_P={x_P:.6f}, x_Q={x_Q:.6f}")
    print(f"pp={pp:.6f}, qp={qp:.6f}, cp={cp:.6f}, sp={sp:.6f}")
    print(f"dP={dP:.6f}, dQ={dQ:.6f}, s_P={s_P:.6f}, s_Q={s_Q:.6f}")
    print(f"z_I={z_I:.6f} (== x_P={x_P:.6f})")
    print(f"z_EP={z_EP:.6f} (== -(s_P - p)={-(s_P - p):.6f})")
    print(f"z_EQ={z_EQ:.6f} (== c + (s_Q - q)={c + (s_Q - q):.6f})")
    print(f"z_Eu={z_Eu:.6f} (== (sp - pp) - dP={(sp - pp) - dP:.6f})")

    # Now probe the EXACT first-return map for 200 sample points z in (0, c) leaving PQ going OUTSIDE (-n_PQ)
    # and also check the exact map on spoke uA going CCW!
    print("\n--- Probing 1-step map from PQ going OUTSIDE (-n_PQ) until next crossing of PQ ---")
    # Wait: trace from z in (0, c) going OUTSIDE until next crossing of PQ (either IN or OUT)
    samples = np.linspace(0.01 * c, 0.99 * c, 100)
    out_records = []
    for z in samples:
        start = P + z * e_PQ - 1e-6 * n_PQ
        pts, _ = trace_ray(start, -n_PQ, seg, kinds, max_bounces=30)
        # Find first crossing of PQ after start
        for a_pt, b_pt in zip(pts, pts[1:]):
            a_pt, b_pt = np.array(a_pt), np.array(b_pt)
            if abs(np.dot(b_pt - P, n_PQ)) < 1e-6:
                z2 = np.dot(b_pt - P, e_PQ)
                if 0 < z2 < c:
                    # direction: if a_pt has dot > 0, it's going OUT; if < 0, going IN
                    side = "OUT" if np.dot(a_pt - P, n_PQ) > 0 else "IN"
                    out_records.append((z, z2, side))
                    break
    # Group consecutive records by (side, z2 + z or z2 - z)
    print("  Leaving PQ going OUTSIDE:")
    prev_sig = None
    for z, z2, side in out_records:
        slope = -1 if side == "IN" else +1
        val = round(z2 - slope * z, 5)
        sig = (side, slope, val)
        if sig != prev_sig:
            print(f"    starts near z={z:.5f}: next={side}, z' = {slope:+d}*z + ({val:+.6f})")
            prev_sig = sig

    print("  Leaving PQ going INSIDE:")
    in_records = []
    for z in samples:
        start = P + z * e_PQ + 1e-6 * n_PQ
        pts, _ = trace_ray(start, +n_PQ, seg, kinds, max_bounces=30)
        for a_pt, b_pt in zip(pts, pts[1:]):
            a_pt, b_pt = np.array(a_pt), np.array(b_pt)
            if abs(np.dot(b_pt - P, n_PQ)) < 1e-6:
                z2 = np.dot(b_pt - P, e_PQ)
                if 0 < z2 < c:
                    side = "OUT" if np.dot(a_pt - P, n_PQ) > 0 else "IN"
                    in_records.append((z, z2, side))
                    break
    prev_sig = None
    for z, z2, side in in_records:
        slope = -1 if side == "OUT" else +1
        val = round(z2 - slope * z, 5)
        sig = (side, slope, val)
        if sig != prev_sig:
            print(f"    starts near z={z:.5f}: next={side}, z' = {slope:+d}*z + ({val:+.6f})")
            prev_sig = sig

    # Check if EVERY z in (0, c) leaving OUTSIDE has a simple formula in terms of z_I, z_Eu, etc.!
    print("\n--- Checking candidate analytic formulas for the constants ---")
    print(f"  2*z_Eu       = {2 * z_Eu:.6f}")
    print(f"  2*z_I        = {2 * z_I:.6f}")
    print(f"  2*(z_Eu-z_I) = {2 * (z_Eu - z_I):.6f}")
    print(f"  z_I + z_Eu   = {z_I + z_Eu:.6f}")
    print(f"  p - q        = {p - q:.6f}")
    print(f"  pp - qp      = {pp - qp:.6f}")
    print(f"  (pp-qp) - (p-q) = {(pp - qp) - (p - q):.6f}")
    print(f"  s_P - p      = {s_P - p:.6f}")
    print(f"  s_Q - q      = {s_Q - q:.6f}")
    print(f"  (sp - pp) - (sp - qp) = {qp - pp:.6f}")
    # Also check first-return map OUT -> OUT directly!
    out2out = []
    for z in samples:
        start = P + z * e_PQ - 1e-6 * n_PQ
        pts, _ = trace_ray(start, -n_PQ, seg, kinds, max_bounces=200)
        for a_pt, b_pt in zip(pts, pts[1:]):
            a_pt, b_pt = np.array(a_pt), np.array(b_pt)
            if abs(np.dot(b_pt - P, n_PQ)) < 1e-6 and np.dot(a_pt - P, n_PQ) > 1e-6:
                z2 = np.dot(b_pt - P, e_PQ)
                if 0 < z2 < c:
                    out2out.append((z, z2))
                    break
    print("\n  First-return map OUT -> OUT on PQ (0, c):")
    prev = None
    for z, z2 in out2out:
        d = round(z2 - z, 5)
        if d != prev:
            print(f"    z ~ {z:.5f}: z' = z + ({d:+.6f})")
            prev = d


if __name__ == "__main__":
    verify_skeleton_against_cgal()
    analyze_exact_return_map(2)
    analyze_exact_return_map(3)
