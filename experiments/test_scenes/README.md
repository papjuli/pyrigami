# The test scenes, phase by phase

This folder holds a PDF of each of the 17 test scenes in
`src/test_fold_and_cut.py`, with their mountain/valley folds. It also
records how each phase of the algorithm went for each scene. The results
were produced on commit 02c0577, and are in `scenes.out`. The full test
suite passes: 46 tests in about 7 s (`tests.out`).

In short, every scene gets through every phase up to the mountain/valley
folds. Those come from the book's folding, hanging the shadow tree, for 14
scenes. The other 3 are the degenerate ones (`star`, `star of David`,
`triangle grid in line`), and they fall back to folding every crease, with a
few skeleton creases folding against their default. `random 5` is the one
scene that only folds flat with some perpendiculars left unfolded.

## The PDFs

`render_scenes.py` draws each scene in the app, in mountain/valley mode, on
the tests' 900 × 650 canvas. It saves the drawing with the app's own save
code, so each file in `pdf/` is what the app's save button gives: the whole
sheet at 96 canvas pixels to the inch (9.4 × 6.8 in), with a thin frame
showing the edge of the paper.

- **Black:** the cut lines (the polygons' edges), with their corners as blue
  dots, and the shape shaded light blue.
- **Red:** mountain folds. **Blue:** valley folds.
- **Thick dashed red or blue:** skeleton creases folding against their
  default.
- **Thin grey dashed:** perpendiculars left unfolded by hanging the shadow
  tree.
- **Background:** the triangle grid for the three scenes drawn on it, and
  the app's default square grid for the others.

## The phases

1. **Skeleton:** CGAL computes the straight skeleton of the inside of the
   polygons, and of the outside within a huge frame.
2. **Perpendiculars:** traced from each skeleton node towards the cut edges,
   reflecting off skeleton creases. Each must finish, at a node or the paper
   edge, within `MAX_BOUNCES`.
3. **Crease check:** with every perpendicular folded, `folding_problems`
   checks that the crease pattern folds all the cut edges onto one line, and
   `kawasaki_problems` checks Kawasaki's condition at each vertex.
4. **Corridors:** the regions the perpendiculars cut the plane into. Each is
   linear or circular.
5. **Shadow tree:** exists only if every corridor is linear. There is one way
   to hang it for each of its vertices.
6. **Mountain/valley,** as `find_folds` in `src/app.py` does it:
   1. **Book folding:** hang the shadow tree, leave the perpendiculars that
      hanging says to unfolded, and require every skeleton crease to fold the
      default way. It tries each way of hanging, starting with the one
      leaving the least length unfolded on the paper.
   2. **Fallback 1:** fold every crease, with the MaxSAT solver keeping as
      many skeleton defaults as it can.
   3. **Fallback 2:** hang the tree from the first vertex, with defaults
      allowed to break.
7. **Folding every crease:** the tests also try folding every crease on its
   own (`fold_every_crease=True`). This isn't part of the app's search; it
   shows which scenes need perpendiculars left unfolded.

## Results

| Scene | Perpendiculars | Corridors | Shadow tree | Folds found by | Unfolded pieces | Against default | Folding every crease |
|---|---:|---|---|---|---:|---:|---|
| square | 4 | 4 linear | 1 vertex | book | 0 | 0 | flat, 0 against |
| rectangle | 6 | 5 linear | 2 vertices | book | 2 | 0 | flat, 0 against |
| L | 8 | 6 linear | 3 vertices | book | 4 | 0 | flat, 0 against |
| hole and parts | 22 | 13 linear | 10 vertices | book | 10 | 0 | flat, 0 against |
| irregular | 10 | 7 linear | 4 vertices | book | 4 | 0 | flat, 0 against |
| **star** | 0 | 1 (the plane) | empty | **fallback 1** | 0 | 2 | flat, 2 against |
| comb | 31 | 16 linear | 9 vertices | book | 9 | 0 | flat, **7 against** |
| hexagon with hole | 18 | 12 linear | 7 vertices | book | 12 | 0 | flat, 0 against |
| **star of David** | 2 | **2 circular** | **none** | **fallback 1** | 0 | 3 | flat, 3 against |
| **triangle grid in line** | 8 | 5 linear | 4 vertices | **fallback 1** | 0 | 5 | flat, 5 against |
| random 0 | 26 | 13 linear | 10 vertices | book | 12 | 0 | flat, 0 against |
| random 1 | 11 | 7 linear | 5 vertices | book | 4 | 0 | flat, 0 against |
| random 2 | 9 | 7 linear | 3 vertices | book | 4 | 0 | flat, 0 against |
| random 3 | 15 | 7 linear | 6 vertices | book | 4 | 0 | flat, 0 against |
| random 4 | 19 | 7 linear | 7 vertices | book | 7 | 0 | flat, 0 against |
| **random 5** | 19 | 11 linear | 10 vertices | book | 8 | 0 | **no valid assignment** |
| random 6 | 10 | 7 linear | 4 vertices | book | 4 | 0 | flat, 0 against |

The perpendiculars are counted as pieces on the paper. Every corridor reaches
the paper in every scene.

### Phases 1 to 5 work for every scene

CGAL computes every skeleton, and every perpendicular finishes. With every
perpendicular folded, the whole crease pattern passes both the fold-and-cut
check and Kawasaki's condition in all 17 scenes. Every set of mountain/valley
folds found, by the app's search or by folding every crease, passes
`mountain_valley_problems`.

### Book folding works for 14 scenes, always on the first try

In each of the 14, the first way of hanging tried, which leaves the least
length unfolded, already works. No scene needs a second way of hanging, and
no scene reaches fallback 2. None of the 14 has a skeleton crease folding
against its default, as the book's folding promises.

- **square:** all four perpendiculars meet in the middle, so the tree has a
  single vertex and hanging it leaves nothing unfolded. This is the book's
  folding even though every crease is folded. The app's status line says
  "with every crease folded" here, the same as it says for the fallback, so
  only the absence of dashed creases tells them apart.
- **rectangle, L, irregular, random 1, 2 and 6:** small trees (2 to 5
  vertices), with 2 to 4 pieces of perpendiculars unfolded.
- **hole and parts:** a square with a hole plus two separate squares; the
  10-vertex tree leaves 10 pieces unfolded.
- **hexagon with hole:** on the triangle grid. It leaves 12 pieces unfolded,
  tied with `random 0` for the most.
- **random 0:** some perpendiculars leave the paper, reflect off the skeleton
  outside it and come back. 12 pieces stay unfolded, about 5100 px of
  perpendicular.
- **comb:** the tree keeps every skeleton default, while folding every crease
  needs 7 skeleton crease pieces against their default. This is where hanging
  the tree helps most.
- **random 5:** see the next section.

### random 5 needs the shadow tree

Folding every crease has no valid mountain/valley assignment for `random 5`
(see `../why_not_flat/`). Hanging the shadow tree leaves 8 pieces of
perpendiculars unfolded, about 5500 px, the most of any scene. That works on
the first try, with every skeleton default kept. It is the one scene where
leaving perpendiculars unfolded is needed rather than optional.

### Three degenerate scenes fall back to folding every crease

These are the scenes listed in `NOT_BOOK_FOLDING` in the tests. Each ends up
with the same folds as folding every crease, with a few skeleton creases
against their default (dashed in the PDFs).

- **star:** all the skeleton arcs of the regular 7-pointed star meet in the
  middle, so there are no perpendiculars. The tree is empty and its one way
  of hanging is the bare skeleton. With the defaults required, that fails;
  folding every crease works with 2 skeleton pieces against the default.
- **star of David:** its 2 perpendiculars run between the same two skeleton
  nodes in the middle of the star, and close up into a small rhombus. This
  makes 2 circular corridors, the inside of the rhombus and everything else,
  so there is no shadow tree to hang. Book folding is skipped, and folding
  every crease works with 3 pieces against the default. It is the only scene
  with circular corridors.
- **triangle grid in line:** it has a tree, 4 vertices, but the cut edges in
  line make all 4 ways of hanging it fail with the defaults required. Folding
  every crease works with 5 pieces against the default.

### Speed

Each scene takes under 1 s through all the phases. The slowest solver calls
are `random 5` (0.14 s) and `comb` (0.13 s).

## Files

Run the scripts from the repository root with the project's virtual
environment. `render_scenes.py` needs a display, which Xvfb can provide.

- `render_scenes.py` (`scenes.out`): draws and saves each scene's PDF, then
  prints a block per scene with each phase's outcome, the solver calls and
  the app's status line, and a summary table. It checks each scene against
  the tests' expectations. About 5 s:
  `xvfb-run -a venv/bin/python experiments/test_scenes/render_scenes.py`.
  To tell which way `find_folds` took, it records the calls to
  `mountain_valley.assign()` instead of repeating the search.
- `tests.out`: the output of
  `xvfb-run -a venv/bin/python -m unittest -v`.
- `pdf/`: one PDF per scene, named after it (`random 5` is `random_5.pdf`).
