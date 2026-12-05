# Why `random 5` doesn't fold flat

`random 5` is the one test scene (in `src/test_fold_and_cut.py`) whose crease
pattern gets no mountain/valley folds from `mountain_valley.assign()`. The
scripts in this folder look into why. The results were produced on commit
2438dc1 and are in the `.out` files next to the scripts.

In short, the solver is right that these creases can't fold flat with every
one of them folded. But the straight skeleton method doesn't ask for that,
and with some perpendiculars left unfolded, the scene does fold flat.

## The conflict is real

`why_not_flat.py` rebuilds the solver's hard constraints, finds a minimal set
of them that contradict each other, and checks each one against where the
faces land. For `random 5`:

- **44 constraints** conflict: 38 taco-tortilla, 4 tortilla-tortilla and
  2 taco-taco. With `--svg`, it draws them: the faces involved form a ring
  around the pocket outside the notch of the polygon.
- **Not rounding:** they are all 23 to 200 px in size, while the solver's
  cutoffs are at most 0.03.
- **Not a bug in the constraints:** all 44 match the folded faces.
- **An odd cycle:** they are all parity constraints, so following them around
  puts some face both above and below another one.

## The method leaves some perpendiculars unfolded

Geometric Folding Algorithms (Demaine and O'Rourke, Section 17.1) proves that
the crease pattern folds flat when all its corridors are linear, but with
"all creases except possibly for some perpendicular edges" (Theorem 17.1.6).
All 11 of `random 5`'s corridors are linear, in the whole plane, as the
app's corridors mode shows.

`unfold_perpendiculars.py` leaves out each perpendicular, and each pair
starting at the same skeleton node. Leaving out a single perpendicular always
breaks the fold checks. Leaving out two of the three at a node keeps them in
15 cases, and 8 of these fold flat.

So `random 5` needs the code to choose which perpendiculars to leave
unfolded, not other creases. The app now does this as the book does, by
hanging the shadow tree (see `src/shadow_tree.py`); the scripts here still fold
every crease, with `compute_creases(..., fold_every_crease=True)`.
