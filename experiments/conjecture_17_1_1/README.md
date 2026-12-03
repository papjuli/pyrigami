# Experiments on Conjecture 17.1.1 (Geometric Folding Algorithms)

This folder contains numerical experiments and verification scripts for our disproof of **Conjecture 17.1.1** (and **Conjecture 17.1.3**) from Demaine & O'Rourke, *Geometric Folding Algorithms* (Chapter 17, Section 17.1.3.2).

## Summary of Result

**Conjecture 17.1.1 is FALSE.**

There exists a 6-vertex, 9-edge, simple, connected planar graph $G_1 = K_4 \cup \triangle uPQ$ (all vertices of degree $\ge 2$) and an explicit nonempty open ball $U \subset (\mathbb{R}^2)^6$ of straight-line planar embeddings such that for almost every embedding in $U$ (in fact, outside a measure-0 countable union of codimension-1 sets), the perpendicular crease leaving the incenter $I$ of $\triangle uPQ$ toward $PQ$ never terminates and is **dense in a nonempty open 2D annulus** around $u$.

Explicit base embedding (with perturbation radius $\varepsilon = 0.1$ around every vertex):
- $u_0 = (0, 0)$, $A_0 = (1000, 0)$, $B_0 = (0, 1000)$, $C_0 = (-1000, -1000)$
- $P_0 = (8, 3)$, $Q_0 = (4, 6)$

A 7-vertex variant $G_2 = K_4 \sqcup \triangle H$ with no pinched faces (every face is a simple polygon or a simple polygon with a simple polygonal hole) also produces dense perpendiculars on an open set of embeddings, verified directly via CGAL (`compas_cgal`).

## Files

- `verify_disproof.py`: Main verification script. Checks all geometric inequalities on 1,000 random embeddings in $U$, verifies the exact 1-step map and exact circle rotation orbit $t_n = (-2na) \bmod 2b$, cross-checks the analytic straight skeleton of face $F_1$ against CGAL, verifies the non-pinched 7-vertex variant $G_2$ directly with CGAL, and renders `counterexample_6v.png`.
- `test_connected_6v.py`: Analytic straight skeleton builder and ray tracer for $G_1$.
- `check_uA_map.py`, `verify_exact_6v.py`, `trace_symbolic_6v.py`: Diagnostic scripts that probe the exact piecewise-isometric return map on $uA$ and $PQ$.
- `test_k4_hole.py`, `analyze_k4.py`: Experiments on wheel graphs $W_k$ with a disjoint triangular hole $H$ using CGAL.
- `counterexample_6v.png`: Visualization of the dense perpendicular path from $I$ in the base embedding of $G_1$.
