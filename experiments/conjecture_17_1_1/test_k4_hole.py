"""
Test whether a plane graph with a degree-4 (or degree-3) vertex u and a small
hole H inside one incident face traps dense perpendiculars on an OPEN set of embeddings!
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.geometry import skeleton_arcs
from src.fold_and_cut import SKELETON, CUT, BORDER, node_perpendiculars


def build_wheel_plus_hole(u, outer_pts, H, extra_holes=None):
    """Build regions and cut_edges for a wheel with hub u, rim outer_pts, and hole(s)."""
    k = len(outer_pts)
    extra_holes = extra_holes or {}
    xs = [p[0] for p in [u] + outer_pts + H]
    ys = [p[1] for p in [u] + outer_pts + H]
    m = 5.0 * max(max(xs) - min(xs), max(ys) - min(ys))
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    frame = [(cx - m, cy - m), (cx + m, cy - m), (cx + m, cy + m), (cx - m, cy + m)]

    regions = []
    cut_edges = []
    for i in range(k):
        a = outer_pts[i]
        b = outer_pts[(i + 1) % k]
        face = [u, a, b]
        holes = []
        if i == 0:
            holes.append(H)
        if i in extra_holes:
            holes.extend(extra_holes[i])
        regions.append((skeleton_arcs(face, holes), [face] + holes, True))
        cut_edges.append((u, a))
        cut_edges.append((a, b))
        for h in holes:
            regions.append((skeleton_arcs(h, []), [h], True))
            for j in range(len(h)):
                cut_edges.append((h[j], h[(j + 1) % len(h)]))

    regions.append((skeleton_arcs(frame, [outer_pts]), [frame, outer_pts], False))
    bounds = (cx - m / 2, cy - m / 2, cx + m / 2, cy + m / 2)
    return regions, cut_edges, bounds


def trace_long(start, direction, seg, kinds, max_bounces=5000):
    EPS = 1e-7
    q = np.array(start, dtype=float)
    d = np.array(direction, dtype=float)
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
            u = (aq[:, 0] * d[1] - aq[:, 1] * d[0]) / denom
        tol = EPS / length
        hits = np.flatnonzero((np.abs(denom) > 1e-12) & (s > EPS)
                              & (u > -tol) & (u < 1 + tol))
        if len(hits) == 0:
            reason = "no_hit"
            break
        s_min = np.min(s[hits])
        near_hits = hits[s[hits] < s_min + 1e-6]
        i = hits[np.argmin(s[hits])]
        q = q + s[i] * d
        points.append(tuple(q))

        if kinds[i] == BORDER:
            reason = "border"
            break
        key = (int(i), round(float(q[0]) * 1e4), round(float(q[1]) * 1e4))
        if any(np.hypot(*(q - p)) < 1e-5 and np.dot(d, e) > 1 - 1e-5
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


def run_test(k=4, seed=0):
    rng = np.random.default_rng(seed)
    R = 500.0
    u = (rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3))
    outer_pts = [
        (R * math.cos(2 * math.pi * i / k) + rng.uniform(-10, 10),
         R * math.sin(2 * math.pi * i / k) + rng.uniform(-10, 10))
        for i in range(k)
    ]
    # Small triangle H inside wedge 0 (between angle 0 and 2pi/k)
    ang = math.pi / k
    hx = 8.0 * math.cos(ang) + rng.uniform(-0.5, 0.5)
    hy = 8.0 * math.sin(ang) + rng.uniform(-0.5, 0.5)
    H = [
        (hx + rng.uniform(-0.2, 0.2), hy + rng.uniform(-0.2, 0.2)),
        (hx + 2.1 + rng.uniform(-0.2, 0.2), hy + 0.4 + rng.uniform(-0.2, 0.2)),
        (hx + 0.7 + rng.uniform(-0.2, 0.2), hy + 2.3 + rng.uniform(-0.2, 0.2)),
    ]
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
    max_bounces_paths = []
    for idx, (st, dr) in enumerate(starts):
        pts, reason = trace_long(st, dr, seg, kinds, max_bounces=2000)
        key = reason.split("_")[0]
        counts[key] = counts.get(key, 0) + 1
        if reason == "max_bounces":
            arr = np.array(pts)
            rad = np.max(np.hypot(arr[:, 0] - u[0], arr[:, 1] - u[1]))
            max_bounces_paths.append((idx, st, rad, len(pts)))
    print(f"k={k} seed={seed}: total={len(starts)}, counts={counts}, infinite_bounded={len(max_bounces_paths)}")
    for idx, st, rad, npts in max_bounces_paths[:4]:
        print(f"  path {idx} start=({st[0]:.2f},{st[1]:.2f}) max_rad={rad:.2f} steps={npts}")


if __name__ == "__main__":
    for k in (3, 4):
        for s in range(5):
            run_test(k, s)
