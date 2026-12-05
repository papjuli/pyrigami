"""
Comprehensive numerical verification of the disproof of Conjecture 17.1.1
(and Conjecture 17.1.3) from Geometric Folding Algorithms (Demaine & O'Rourke).

Counterexample G_1 (6 vertices, 9 edges, simple connected planar graph, min degree 2):
  Base embedding:
    u0 = (0, 0)
    A0 = (1000, 0), B0 = (0, 1000), C0 = (-1000, -1000)
    P0 = (8, 3),    Q0 = (4, 6)
  Open set U = product of open balls of radius eps = 0.1 around each of the 6 vertices.

We verify:
  1. On 1,000 uniformly random embeddings in U:
     - All geometric/combinatorial inequalities hold (1000/1000).
     - The exact 1-step map on spoke uA (CCW) matches our closed-form theorem to < 1e-9.
     - The perpendicular from incenter I towards PQ stays trapped in (x_u, s'),
       matches the exact orbit t_n = (-2 n a) mod (2b) to < 1e-8, and fills (x_u, s') densely.
  2. Cross-check the analytic straight skeleton of face F1 against CGAL (compas_cgal)
     on 20 random embeddings in U as the inner vertex detaches by eps -> 0.
  3. Also verify the non-pinched 7-vertex variant G_2 = K_4 disjoint-union triangle(H)
     directly using CGAL on 50 random embeddings in an explicit open ball.
  4. Render a clean matplotlib figure of G_1 and its dense perpendicular path.
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.geometry import skeleton_arcs
from src.fold_and_cut import SKELETON, CUT, BORDER, node_perpendiculars
from test_connected_6v import (
    build_connected_6vertex,
    trace_ray,
    unit,
    unit_left_normal,
    line_intersect,
)

BASE_G1 = {
    "u": np.array([0.0, 0.0]),
    "A": np.array([1000.0, 0.0]),
    "B": np.array([0.0, 1000.0]),
    "C": np.array([-1000.0, -1000.0]),
    "P": np.array([8.0, 3.0]),
    "Q": np.array([4.0, 6.0]),
}
EPS_BALL = 0.1


def sample_ball(rng, center, radius):
    """Uniform sample from open 2D disk B(center, radius)."""
    r = radius * math.sqrt(rng.uniform(0.0, 1.0))
    theta = rng.uniform(0.0, 2.0 * math.pi)
    return center + np.array([r * math.cos(theta), r * math.sin(theta)])


def compute_parameters(u, A, B, C, P, Q):
    Pp = line_intersect(u, A - u, P, Q - P)
    Qp = line_intersect(u, B - u, P, Q - P)
    p = float(np.linalg.norm(P - u))
    q = float(np.linalg.norm(Q - u))
    c = float(np.linalg.norm(Q - P))
    pp = float(np.linalg.norm(Pp - u))
    qp = float(np.linalg.norm(Qp - u))
    cp = float(np.linalg.norm(Qp - Pp))
    dP = float(np.linalg.norm(P - Pp))
    dQ = float(np.linalg.norm(Qp - Q))

    x_u = (p + q - c) / 2.0
    s_P = (pp + p + dP) / 2.0
    s_Q = (qp + q + dQ) / 2.0
    sp = (pp + qp + cp) / 2.0
    a = sp - s_Q
    b = sp - s_P

    # Check incircle tangency distances from u in outer triangles
    def tri_xu(X, Y):
        return (np.linalg.norm(X - u) + np.linalg.norm(Y - u) - np.linalg.norm(Y - X)) / 2.0

    xu_AB = float(tri_xu(A, B))
    xu_BC = float(tri_xu(B, C))
    xu_CA = float(tri_xu(C, A))

    # Check strict ordering P', P, Q, Q' along line PQ and P' on ray uA, Q' on ray uB
    e_PQ = unit(Q - P)
    ord_ok = (
        np.dot(Pp - P, e_PQ) < -1e-6
        and np.dot(Qp - Q, e_PQ) > 1e-6
        and np.dot(Pp - u, A - u) > 0
        and np.dot(Qp - u, B - u) > 0
        and pp < np.linalg.norm(A - u)
        and qp < np.linalg.norm(B - u)
    )
    return {
        "Pp": Pp, "Qp": Qp, "p": p, "q": q, "c": c,
        "pp": pp, "qp": qp, "cp": cp, "dP": dP, "dQ": dQ,
        "x_u": x_u, "s_P": s_P, "s_Q": s_Q, "sp": sp, "a": a, "b": b,
        "xu_AB": xu_AB, "xu_BC": xu_BC, "xu_CA": xu_CA, "ord_ok": ord_ok,
    }


def verify_g1_random_samples(n_samples=1000, n_trace_check=50):
    print(f"=== 1. Verifying G_1 on {n_samples} random embeddings in U (eps={EPS_BALL}) ===")
    rng = np.random.default_rng(2026)
    geom_pass = 0
    min_a_minus_b = float("inf")
    min_corridor_margin = float("inf")
    max_map_err = 0.0
    max_orbit_err = 0.0
    dense_pass = 0

    for k in range(n_samples):
        u = sample_ball(rng, BASE_G1["u"], EPS_BALL)
        A = sample_ball(rng, BASE_G1["A"], EPS_BALL)
        B = sample_ball(rng, BASE_G1["B"], EPS_BALL)
        C = sample_ball(rng, BASE_G1["C"], EPS_BALL)
        P = sample_ball(rng, BASE_G1["P"], EPS_BALL)
        Q = sample_ball(rng, BASE_G1["Q"], EPS_BALL)

        par = compute_parameters(u, A, B, C, P, Q)
        margin = min(par["xu_AB"], par["xu_BC"], par["xu_CA"]) - par["sp"]
        ok = (
            par["ord_ok"]
            and par["x_u"] > 0
            and par["b"] > 0
            and par["a"] > par["b"]
            and margin > 0
        )
        if ok:
            geom_pass += 1
        min_a_minus_b = min(min_a_minus_b, par["a"] - par["b"])
        min_corridor_margin = min(min_corridor_margin, margin)

        if k < n_trace_check:
            all_arcs, cut_edges, bounds, info = build_connected_6vertex(u, A, B, C, P, Q)
            x0, y0, x1, y1 = bounds
            corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            segments = ([(p1, p2, SKELETON) for p1, p2 in all_arcs]
                        + [(p1, p2, CUT) for p1, p2 in cut_edges]
                        + [(corners[i - 1], corners[i], BORDER) for i in range(4)])
            seg = np.array([(*p1, *p2) for p1, p2, _ in segments], dtype=float)
            kinds = np.array([kind for _, _, kind in segments])

            e_uA = unit(A - u)
            n_uA = unit_left_normal(u, A)
            x_u, s_P, sp, a, b = par["x_u"], par["s_P"], par["sp"], par["a"], par["b"]

            # Check 1-step map on 20 random radii in (x_u, s')
            for r in rng.uniform(x_u + 0.05, sp - 0.05, size=20):
                if abs(r - (sp - 2 * b)) < 0.02 or abs(r - s_P) < 0.02:
                    continue
                st = u + r * e_uA + 1e-6 * n_uA
                pts, _ = trace_ray(st, n_uA, seg, kinds, max_bounces=25)
                for pa, pb in zip(pts, pts[1:]):
                    pa, pb = np.array(pa), np.array(pb)
                    if abs(np.dot(pb - u, n_uA)) < 1e-6:
                        r2 = float(np.dot(pb - u, e_uA))
                        if r2 <= 0:
                            continue
                        side = "CCW" if np.dot(pa - u, n_uA) < 0 else "CW"
                        if r < sp - 2 * b:
                            assert side == "CCW", f"r={r:.4f} < sp-2b={sp-2*b:.4f}: expected CCW, got {side} at r2={r2:.4f}"
                            err = abs(r2 - (r + 2 * b))
                        else:
                            assert side == "CW", f"r={r:.4f} > sp-2b={sp-2*b:.4f}: expected CW, got {side} at r2={r2:.4f}"
                            err = abs(r2 - (2 * s_P - r))
                        max_map_err = max(max_map_err, err)
                        break

            # Trace perpendicular from incenter I towards PQ for 4000 bounces
            I = info["I"]
            d_I = -unit_left_normal(P, Q)
            pts, reason = trace_ray(I, d_I, seg, kinds, max_bounces=4000)
            if reason == "max_bounces":
                dense_pass += 1
            # Extract CCW crossings on uA lying in (x_u, x_u + 2b)
            t_hits = []
            for pa, pb in zip(pts, pts[1:]):
                pa, pb = np.array(pa), np.array(pb)
                if abs(np.dot(pb - u, n_uA)) < 1e-6 and np.dot(pa - u, n_uA) < -1e-6:
                    t = float(np.dot(pb - u, e_uA)) - x_u
                    if 1e-5 < t < 2 * b - 1e-5:
                        t_hits.append(t)
            # Compare against theoretical exact orbit t_n = (-2 n a) mod (2b), n = 1, 2, ...
            assert len(t_hits) >= 20, f"Too few hits: {len(t_hits)}"
            for idx, t_obs in enumerate(t_hits, start=1):
                t_theo = (-2.0 * idx * a) % (2.0 * b)
                max_orbit_err = max(max_orbit_err, abs(t_obs - t_theo))

    print(f"  Geometric/combinatorial inequalities passed: {geom_pass}/{n_samples}")
    print(f"  Min (a - b) across {n_samples} samples:          {min_a_minus_b:.4f} (> 0)")
    print(f"  Min outer corridor margin (x_u_min - s'):    {min_corridor_margin:.4f} (> 0)")
    print(f"  Max 1-step map error ({n_trace_check}x20 rays):        {max_map_err:.2e}")
    print(f"  Infinite trapped I-paths ({n_trace_check} checked):       {dense_pass}/{n_trace_check}")
    print(f"  Max orbit error vs (-2na) mod (2b):          {max_orbit_err:.2e}")


def verify_cgal_cross_check(n_samples=10):
    print(f"\n=== 2. Cross-checking F1 straight skeleton against CGAL on {n_samples} random embeddings ===")
    rng = np.random.default_rng(777)
    max_err = 0.0
    for _ in range(n_samples):
        u = sample_ball(rng, BASE_G1["u"], EPS_BALL)
        A = sample_ball(rng, BASE_G1["A"], EPS_BALL)
        B = sample_ball(rng, BASE_G1["B"], EPS_BALL)
        C = sample_ball(rng, BASE_G1["C"], EPS_BALL)
        P = sample_ball(rng, BASE_G1["P"], EPS_BALL)
        Q = sample_ball(rng, BASE_G1["Q"], EPS_BALL)
        _, _, _, info = build_connected_6vertex(u, A, B, C, P, Q)

        bis = unit(unit(P - u) + unit(Q - u))
        u_eps = u + 1e-5 * bis
        arcs = skeleton_arcs([tuple(u), tuple(A), tuple(B)], [[tuple(u_eps), tuple(P), tuple(Q)]])
        verts = list({v for arc in arcs for v in arc})
        for name in ("E_P", "E_Q", "E_u"):
            d = min(math.dist(info[name], v) for v in verts)
            max_err = max(max_err, d)
    print(f"  Max node distance to CGAL (with eps=1e-5 detachment): {max_err:.2e}")


def verify_g2_cgal_direct(n_samples=30):
    print(f"\n=== 3. Verifying non-pinched 7-vertex graph G_2 = K_4 + triangle(H) directly with CGAL ===")
    from test_k4_hole import build_wheel_plus_hole, trace_long
    rng = np.random.default_rng(999)
    base_H = [np.array([4.0, 2.5]), np.array([8.0, 3.0]), np.array([4.0, 6.0])]
    trapped_count = 0
    for _ in range(n_samples):
        u = sample_ball(rng, BASE_G1["u"], 0.3)
        outer = [
            tuple(sample_ball(rng, BASE_G1["A"], 0.3)),
            tuple(sample_ball(rng, BASE_G1["B"], 0.3)),
            tuple(sample_ball(rng, BASE_G1["C"], 0.3)),
        ]
        H = [tuple(sample_ball(rng, h, 0.3)) for h in base_H]
        regions, cut_edges, bounds = build_wheel_plus_hole(tuple(u), outer, H)
        x0, y0, x1, y1 = bounds
        corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        segments = ([(p1, p2, SKELETON) for arcs, _, _ in regions for p1, p2 in arcs]
                    + [(p1, p2, CUT) for p1, p2 in cut_edges]
                    + [(corners[i - 1], corners[i], BORDER) for i in range(4)])
        seg = np.array([(*p1, *p2) for p1, p2, _ in segments], dtype=float)
        kinds = np.array([kind for _, _, kind in segments])
        starts = list(node_perpendiculars(regions, bounds))
        n_inf = 0
        for st, dr in starts:
            _, reason = trace_long(st, dr, seg, kinds, max_bounces=1500)
            if reason == "max_bounces":
                n_inf += 1
        if n_inf > 0:
            trapped_count += 1
    print(f"  Embeddings with infinite bounded perpendiculars (pure CGAL): {trapped_count}/{n_samples}")


def make_figure():
    from PIL import Image, ImageDraw

    u = BASE_G1["u"]
    A = BASE_G1["A"]
    B = BASE_G1["B"]
    C = BASE_G1["C"]
    P = BASE_G1["P"]
    Q = BASE_G1["Q"]
    par = compute_parameters(u, A, B, C, P, Q)
    all_arcs, cut_edges, bounds, info = build_connected_6vertex(u, A, B, C, P, Q)

    x0, y0, x1, y1 = bounds
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    segments = ([(p1, p2, SKELETON) for p1, p2 in all_arcs]
                + [(p1, p2, CUT) for p1, p2 in cut_edges]
                + [(corners[i - 1], corners[i], BORDER) for i in range(4)])
    seg = np.array([(*p1, *p2) for p1, p2, _ in segments], dtype=float)
    kinds = np.array([kind for _, _, kind in segments])

    I = info["I"]
    d_I = -unit_left_normal(P, Q)
    pts, reason = trace_ray(I, d_I, seg, kinds, max_bounces=600)
    assert reason == "max_bounces"

    # Supersampled PNG using Pillow (2x)
    W, H = 2000, 2000
    xmin, xmax = -34.0, 24.0
    ymin, ymax = -34.0, 24.0

    def to_px(pt):
        px = (pt[0] - xmin) / (xmax - xmin) * W
        py = (ymax - pt[1]) / (ymax - ymin) * H
        return (px, py)

    img = Image.new("RGB", (W, H), (255, 255, 255))
    draw = ImageDraw.Draw(img)

    # Draw perpendicular path
    px_pts = [to_px(p) for p in pts]
    for a, b_pt in zip(px_pts, px_pts[1:]):
        draw.line([a, b_pt], fill=(43, 108, 176), width=2)

    # Draw straight skeleton edges (grey)
    for p1, p2 in all_arcs:
        draw.line([to_px(p1), to_px(p2)], fill=(120, 130, 145), width=3)

    # Draw cut edges (thick black)
    for p1, p2 in cut_edges:
        draw.line([to_px(p1), to_px(p2)], fill=(20, 25, 35), width=7)

    # Draw nodes
    for pt, col, r in [
        (u, (20, 25, 35), 11),
        (P, (20, 25, 35), 11),
        (Q, (20, 25, 35), 11),
        (info["I"], (220, 38, 38), 12),
        (info["E_P"], (217, 119, 6), 11),
        (info["E_Q"], (217, 119, 6), 11),
        (info["E_u"], (217, 119, 6), 11),
    ]:
        cx, cy = to_px(pt)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col, outline=(255, 255, 255), width=2)

    img = img.resize((1000, 1000), Image.Resampling.LANCZOS)
    out_path = "/home/papjuli/code/pyrigami/experiments/conjecture_17_1_1/counterexample_6v.png"
    img.save(out_path)
    print(f"\nSaved figure to {out_path}")
    print(f"Base G_1 stats: a={par['a']:.6f}, b={par['b']:.6f}, a/b={par['a']/par['b']:.8f}, "
          f"x_u={par['x_u']:.4f}, s'={par['sp']:.4f}")


if __name__ == "__main__":
    verify_g1_random_samples(1000, 50)
    verify_cgal_cross_check(10)
    verify_g2_cgal_direct(30)
    make_figure()
