# Comparison with One Straight Cut

[One Straight Cut](https://artwaste.land/strata/one-straight-cut/) is a web
page that builds fold-and-cut crease patterns with the same straight skeleton
method (Demaine, Demaine and Lubiw) as this repository. This folder compares
the two and holds a census of this repository's code over random polygons,
which the comparison prompted.

The comparison is based on the page's
[engine.js](https://artwaste.land/strata/one-straight-cut/engine.js), the only
file the page imports, as fetched on 2 November 2026. The census results were
produced on commit 54d0f44.

Both build the same crease pattern by the same construction. The difference
is mountain/valley: the page stops before it, and the census shows that this
repository's solver fails more often than the test shapes suggest.

## Where the two match

- **Skeleton:** each polygon's inside, plus the outside computed inside a huge
  frame (theirs 6× the sheet diagonal, ours 3×).
- **Perpendiculars:** they start at each skeleton node and head for each
  face's cut edge, but only if they point into that face's corner. The page
  found and fixed the same bug this repository fixed with `inside_corner`.
  Perpendiculars pass straight through cut edges and are mirrored at skeleton
  edges.
- **Checking:** both walk the faces composing reflections, with no reflection
  across cut edges. Both then check that the fold is consistent, that the cut
  edges land on one line and that nothing else does. Both also check
  Kawasaki's condition per vertex.
- **Skeleton mountain/valley:** the page's "ridge"/"gutter" marks follow the
  same rule from the original paper as `fold_and_cut.skeleton_folds`.

## Where they differ

| | One Straight Cut | This repository |
|---|---|---|
| Stack | One JavaScript file in the browser, no dependencies, millimetres, printable with a ruler, shows the folded state | Python with CGAL, shapely, numpy and python-sat; Tk GUI in pixels; no folded view |
| Skeleton | Own shrinking-front simulation, checked against CGAL offline | CGAL directly |
| Holes | Not in the UI (each shape gets its own skeleton) | Supported (polygons nested inside others become holes) |
| Where a perpendicular ends | Only at the sheet edge. At a skeleton node it bounces off one of the arcs and keeps going; duplicates merge when the creases are split into faces | At a node or the paper edge; closed loops detected; reversed duplicates dropped |
| Bounce cap | 4096 | 300 |
| Extra checks | Maps the cut line back onto the sheet and compares it with the outline; checks that inside and outside fall on opposite sides | Checks for faces crossing the cut line and for crease vertices touching it |
| Perpendicular mountain/valley | Not marked. The page says it depends on the layer order, which is hard in general | Solved with MaxSAT, which also reverses skeleton defaults where needed (star 2, comb 7) |
| Testing | 300 random polygons (297 certified), deliberately broken patterns, a slider that breaks a crease | 14 test shapes, a missing perpendicular, a flipped fold |

The page's certificate covers only the fold ignoring the order of the layers,
the same as `fold_check.folding_problems`. It would pass "random 5" and all
the other shapes below that have no layer order. Its marks would also include
skeleton defaults that the star and comb test shapes show can't all hold when
every perpendicular is folded.

One small gap on this repository's side: the "touching" check in
`folding_problems` looks at crease vertices, not whole edges. A crease piece
with both ends on cut edges that lands on the cut line would get past it; the
page's per-edge check would catch it.

## What the census found

The census uses 200 polygons from the tests' `random_polygon`, seeds 100 to
299.

1. **The bounce cap of 300 is too low.** Two polygons (seeds 171 and 261) need
   572 and 2064 bounces, so the default cap rejects them even though they fold
   correctly. At a cap of 5000, all 195 valid polygons finish and pass the
   fold check, in under 10 s in total. The page reports the same problem: a
   cap of 64 refused one polygon in five.
2. **The mountain/valley step fails on 53 of 195 polygons (27%).** These are
   genuine, as checked on six of them and on "random 5": the fold is
   consistent, and there is no valid layer order even with no preferred
   skeleton folds. So "random 5" isn't a rare case.
3. **Folding fewer perpendiculars fixes all seven failures tested.** For
   "random 5" and seeds 105, 143, 200, 228, 258 and 269, no single
   perpendicular can be left out, but each has several pairs that can: the
   pattern still passes the fold and Kawasaki checks, and a valid layer order
   exists. This matches Demaine's description, which the page quotes: the
   method folds "a subset of the perpendicular creases (and a few more
   auxiliary creases)".
4. **Some solves are slow.** Most take 0.1 s, but two take about 20 s and 35 s, and
   four ran past the 60 s limit. Two of those four are the long-bounce shapes,
   which the default cap rejects before they reach the solver.
5. **The test generator makes bad polygons.** `random_polygon` produces a
   self-crossing polygon for 5 of the 200 seeds, whenever all its corners fall
   within half a turn of the centre. CGAL crashes the process on those. The
   app checks for self-crossing first and the test seeds 0–6 are fine, so only
   scripts like these hit it; they skip those seeds.

## Possible next steps

- Raise `MAX_BOUNCES` in `src/fold_and_cut.py` to about 5000.
- Let the solver choose which perpendiculars to fold. This is the real fix for
  finding 2, but a bigger change, because leaving a perpendicular out changes
  where faces land.
- Make `random_polygon` always produce a simple polygon.
- Optionally, add the page's check of the cut line mapped back onto the sheet.

## Files

Run the scripts from the repository root with the project's virtual
environment, for example `venv/bin/python experiments/comparison/census.py`. Each prints
one line per polygon or case, then a summary; the `.out` files hold their
output.

- `census.py` (`census.out`): bounce counts and the fold check for each
  polygon, with the cap raised to 5000. About 10 s. Findings 1 and 5.
- `mv_census.py` (`mv_census.out`): whether the mountain/valley solver finds
  an assignment for each polygon, each in its own process with a 60 s limit.
  About 8 minutes. Findings 2 and 4.
- `failing_cases.py` (`failing_cases.out`): for some polygons with no
  assignment, checks that the failure is genuine, then looks for the fewest
  perpendiculars to leave out. A few minutes. Findings 2 and 3.

## Sources

- [One Straight Cut](https://artwaste.land/strata/one-straight-cut/) and its
  [engine.js](https://artwaste.land/strata/one-straight-cut/engine.js)
- [Demaine, Fold-and-Cut page](https://erikdemaine.org/foldcut/)
