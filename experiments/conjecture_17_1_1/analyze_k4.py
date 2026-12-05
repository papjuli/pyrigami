"""
1. Inspect why k=3 didn't trap in test_k4_hole.py and check k=3 with closer H.
2. Inspect the exact 1D return map of k=4 + hole H (check if it's an irrational rotation / IET!).
3. Test the 7-vertex CONNECTED graph: wheel W_k + small triangle uPQ sharing hub u!
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.geometry import skeleton_arcs
from src.fold_and_cut import SKELETON, CUT, BORDER, node_perpendiculars


def test_k3_closer():
    """Check k=3 (K4 + small hole H) when H is small and close to u, and uAB angle < 90 deg!"""
    print("=== Testing K4 (k=3) with acute angle at wedge 0 ===")
    for seed in range(5):
        rng = np.random.default_rng(seed)
        R = 500.0
        u = (rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2))
        # Make angle uAB ~ 70 deg (acute!), so wavefront corner moves at 1/sin(35) = 1.74 > 1
        angles = [0.0, math.radians(70), math.radians(215)]
        outer_pts = [
            (R * math.cos(a) + rng.uniform(-10, 10),
             R * math.sin(a) + rng.uniform(-10, 10))
            for a in angles
        ]
        # Small triangle H near (8, 5) inside wedge 0 (0 to 70 deg)
        hx, hy = 8.0 + rng.uniform(-0.5, 0.5), 5.0 + rng.uniform(-0.5, 0.5)
        H = [
            (hx + rng.uniform(-0.2, 0.2), hy + rng.uniform(-0.2, 0.2)),
            (hx + 2.0 + rng.uniform(-0.2, 0.2), hy + 0.3 + rng.uniform(-0.2, 0.2)),
            (hx + 0.6 + rng.uniform(-0.2, 0.2), hy + 1.9 + rng.uniform(-0.2, 0.2)),
        ]
        from test_k4_hole import build_wheel_plus_hole, trace_long
        regions, cut_edges, bounds = build_wheel_plus_hole(u, outer_pts, H)
        x0, y0, x1, y1 = bounds
        corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        segments = ([(a, b, SKELETON) for arcs, _, _ in regions for a, b in arcs]
                    + [(a, b, CUT) for a, b in cut_edges]
                    + [(corners[i - 1], corners[i], BORDER) for i in range(4)])
        seg = np.array([(*a, *b) for a, b, _ in segments], dtype=float)
        kinds = np.array([kind for _, _, kind in segments])

        starts = list(node_perpendiculars(regions, bounds))
        counts = {}
        rads = []
        for st, dr in starts:
            pts, reason = trace_long(st, dr, seg, kinds, max_bounces=2000)
            key = reason.split("_")[0]
            counts[key] = counts.get(key, 0) + 1
            if reason == "max_bounces":
                arr = np.array(pts)
                rads.append(float(np.max(np.hypot(arr[:, 0] - u[0], arr[:, 1] - u[1]))))
        print(f"K4+H seed={seed}: total={len(starts)}, counts={counts}, max_rads={[round(r, 1) for r in rads[:4]]}")


def inspect_return_map_k4_hole(seed=0):
    """Inspect the actual crossings on spoke uA for a long trapped perpendicular."""
    print("\n=== Inspecting 1D crossings along spoke uA for K4+H (seed=0) ===")
    rng = np.random.default_rng(seed)
    R = 500.0
    u = np.array([rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2)])
    angles = [0.0, math.radians(70), math.radians(215)]
    outer_pts = [
        (R * math.cos(a) + rng.uniform(-10, 10),
         R * math.sin(a) + rng.uniform(-10, 10))
        for a in angles
    ]
    hx, hy = 8.0 + rng.uniform(-0.5, 0.5), 5.0 + rng.uniform(-0.5, 0.5)
    H = [
        (hx + rng.uniform(-0.2, 0.2), hy + rng.uniform(-0.2, 0.2)),
        (hx + 2.0 + rng.uniform(-0.2, 0.2), hy + 0.3 + rng.uniform(-0.2, 0.2)),
        (hx + 0.6 + rng.uniform(-0.2, 0.2), hy + 1.9 + rng.uniform(-0.2, 0.2)),
    ]
    from test_k4_hole import build_wheel_plus_hole, trace_long
    regions, cut_edges, bounds = build_wheel_plus_hole(tuple(u), outer_pts, H)
    x0, y0, x1, y1 = bounds
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    segments = ([(a, b, SKELETON) for arcs, _, _ in regions for a, b in arcs]
                + [(a, b, CUT) for a, b in cut_edges]
                + [(corners[i - 1], corners[i], BORDER) for i in range(4)])
    seg = np.array([(*a, *b) for a, b, _ in segments], dtype=float)
    kinds = np.array([kind for _, _, kind in segments])

    # Spoke uA unit vector
    A = np.array(outer_pts[0])
    e1 = (A - u) / np.linalg.norm(A - u)
    n1 = np.array([-e1[1], e1[0]])  # CCW normal of uA

    starts = list(node_perpendiculars(regions, bounds))
    for idx, (st, dr) in enumerate(starts):
        pts, reason = trace_long(st, dr, seg, kinds, max_bounces=5000)
        if reason == "max_bounces":
            # Collect all crossings of ray uA going CCW (dot(dir, n1) > 0)
            ccw_r = []
            cw_r = []
            for p, q in zip(pts, pts[1:]):
                p, q = np.array(p), np.array(q)
                dp = np.dot(p - u, n1)
                dq = np.dot(q - u, n1)
                # Check if point q lies on spoke uA (dist to line < 1e-5)
                if abs(dq) < 1e-5:
                    r = np.dot(q - u, e1)
                    if r > 0:
                        if dp < -1e-5:
                            ccw_r.append(r)
                        elif dp > 1e-5:
                            cw_r.append(r)
            ccw_r = np.array(ccw_r)
            diffs = np.diff(ccw_r)
            unique_diffs = np.unique(np.round(diffs, 4))
            print(f"Path {idx}: {len(ccw_r)} CCW crossings on uA, range=[{ccw_r.min():.4f}, {ccw_r.max():.4f}]")
            print(f"  unique step diffs (rounded 4dp): {unique_diffs[:12]} (total unique={len(unique_diffs)})")
            # Check max gap in sorted ccw_r to see if it's dense!
            s_r = np.sort(ccw_r)
            gaps = np.diff(s_r)
            print(f"  top 5 gaps in sorted crossings: {np.sort(gaps)[-5:][::-1]}")
            break


if __name__ == "__main__":
    test_k3_closer()
    inspect_return_map_k4_hole(0)
