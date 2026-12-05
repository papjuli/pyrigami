"""
Print the exact sequence of skeleton/cut edges hit by each piece of the 1D return map
for G_1 = K_4(u, A, B, C) union triangle(u, P, Q), and also inspect why seed=0 escaped.
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from test_connected_6v import build_connected_6vertex, trace_ray, unit, unit_left_normal, line_intersect
from src.fold_and_cut import SKELETON, CUT, BORDER


def inspect_seed(seed):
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

    # Named vertices for labeling segments
    named = {
        "u": u, "A": A, "B": B, "C": C, "P": P, "Q": Q,
        "I": info["I"], "E_P": info["E_P"], "E_Q": info["E_Q"], "E_u": info["E_u"],
    }

    def label_pt(pt):
        for name, v in named.items():
            if np.linalg.norm(np.array(pt) - v) < 1e-4:
                return name
        return f"({pt[0]:.1f},{pt[1]:.1f})"

    x0, y0, x1, y1 = bounds
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    segments = ([(a, b, SKELETON) for a, b in all_arcs]
                + [(a, b, CUT) for a, b in cut_edges]
                + [(corners[i - 1], corners[i], BORDER) for i in range(4)])
    seg_names = (
        [f"SK({label_pt(a)}-{label_pt(b)})" for a, b in all_arcs]
        + [f"CUT({label_pt(a)}-{label_pt(b)})" for a, b in cut_edges]
        + [f"BORDER_{i}" for i in range(4)]
    )
    seg = np.array([(*a, *b) for a, b, _ in segments], dtype=float)
    kinds = np.array([kind for _, _, kind in segments])

    e_PQ = unit(Q - P)
    n_PQ = unit_left_normal(P, Q)
    c = np.linalg.norm(Q - P)

    print(f"=== SEED {seed} ===")
    print(f"  t_I={info['t_I']:.3f}, t_P={info['t_P']:.3f}, t_Q={info['t_Q']:.3f}, t_u={info['t_u']:.3f}, t_AB={info['t_AB']:.3f}")
    # Check distances from u to all 4 nodes
    for name in ("I", "E_P", "E_Q", "E_u"):
        print(f"  |u-{name}| = {np.linalg.norm(info[name] - u):.3f}")
    # Check where P' and Q' are along uA and uB!
    Pp = line_intersect(u, A - u, P, Q - P)
    Qp = line_intersect(u, B - u, P, Q - P)
    print(f"  Pp along uA: {np.dot(Pp - u, unit(A - u)):.3f}, Qp along uB: {np.dot(Qp - u, unit(B - u)):.3f}")

    def trace_labeled(start, direction, max_bounces=20):
        EPS = 1e-8
        q = np.array(start, dtype=float)
        d = unit(direction)
        a = seg[:, :2]
        w = seg[:, 2:] - a
        length = np.hypot(w[:, 0], w[:, 1])
        hits_list = []
        for _ in range(max_bounces):
            denom = d[0] * w[:, 1] - d[1] * w[:, 0]
            aq = a - q
            with np.errstate(divide="ignore", invalid="ignore"):
                s = (aq[:, 0] * w[:, 1] - aq[:, 1] * w[:, 0]) / denom
                u_param = (aq[:, 0] * d[1] - aq[:, 1] * d[0]) / denom
            tol = EPS / length
            hits = np.flatnonzero((np.abs(denom) > 1e-12) & (s > EPS)
                                  & (u_param > -tol) & (u_param < 1 + tol))
            if len(hits) == 0:
                break
            i = hits[np.argmin(s[hits])]
            q = q + s[i] * d
            hits_list.append((seg_names[i], q.copy()))
            if kinds[i] == BORDER:
                break
            if seg_names[i] == "CUT(P-Q)":
                break
            if kinds[i] == SKELETON:
                t = w[i] / length[i]
                d = d - 2 * np.dot(d, t) * t
        return hits_list

    for side_name, mult in [("OUTSIDE", -1), ("INSIDE", +1)]:
        print(f"  Tracing from PQ going {side_name}:")
        seen_seq = set()
        for frac in np.linspace(0.02, 0.98, 40):
            z = frac * c
            st = P + z * e_PQ + mult * 1e-5 * n_PQ
            hl = trace_labeled(st, mult * n_PQ, max_bounces=20)
            seq = tuple(name for name, _ in hl)
            if seq not in seen_seq:
                seen_seq.add(seq)
                z_end = np.dot(hl[-1][1] - P, e_PQ) if hl else float("nan")
                print(f"    z={z:.3f} -> z'={z_end:.3f} | {' -> '.join(seq)}")


if __name__ == "__main__":
    for s in (0, 2, 3):
        inspect_seed(s)
