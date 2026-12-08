# pyrigami

<p align="center">
  <img src="assets/turtle_corridors.png" alt="A turtle on the triangle grid with its corridors shaded" width="49%">
  <img src="assets/tree_MV.png" alt="A Christmas tree with its mountain and valley folds" width="49%">
</p>
<p align="center"><em>Left: a turtle on the triangle grid with its corridors
shaded. Right: a Christmas tree with its mountain (red) and
valley (blue) folds.</em></p>

**pyrigami** is an interactive Python desktop app for visualizing
the fold-and-cut problem: given a polygonal shape, how to fold the
paper flat and make a single cut, so that unfolded we get the desired shape.
You draw polygons and it computes and draws the fold-and-cut crease
pattern, including which creases are mountain and which are valley folds.
The result can be saved as a PDF to print and fold.

Written with the help of Claude Opus 5.5.

## The fold-and-cut problem

Suppose we have a desired shape given as a polygon that we want to cut out
from a sheet of paper.
The problem is how to fold the paper flat so that every edge of the
shape lands on one line, and nothing else does. Cutting along that line then
cuts out exactly the shape. Any shape made of straight edges can be
cut out this way, including shapes with holes and shapes in several pieces.

pyrigami implements the two methods described in *Geometric Folding
Algorithms* (Demaine and O'Rourke, Chapter 17):

- **The straight skeleton method** (Demaine, Demaine and Lubiw). The creases
  are the straight skeleton of the inside and the outside of the polygons,
  plus perpendiculars that run from the skeleton nodes to the cut edges. The
  app follows the book's way of folding them: it hangs the "shadow tree",
  which leaves some perpendiculars unfolded. A MaxSAT solver then finds a valid
  stacking of the layers and reads the mountain/valley folds off it. If that
  fails, the app falls back to folding every crease. The caveat is that this
  method does not always work: a perpendicular can keep bouncing forever
  without closing up, filling a region of the plane densely. The book
  conjectures that this almost never happens (Conjecture 17.1.1), but for
  general graphs this is false (see [below](#disproving-conjecture-1711)).
- **The disk-packing method** (Bern, Demaine, Eppstein and Hayes). It works
  for every shape but makes many more creases. pyrigami computes the disk
  packing and all its creases, but not yet which way each one folds.

You can draw several polygons, which are combined with the even-odd rule. A
polygon inside another one becomes a hole, a polygon inside a hole becomes an
island, and polygons side by side are separate parts.

## Getting started

You need Python 3.10 or newer with Tk. The code was developed on Python 3.12.
On Debian or Ubuntu, Tk and venv come from system packages:

```sh
sudo apt install python3-tk python3-venv
```

Then install the dependencies into a virtual environment and start the app:

```sh
git clone https://github.com/papjuli/pyrigami.git
cd pyrigami
python3 -m venv venv
venv/bin/pip install -r requirements.txt
venv/bin/python main.py
```

The main dependencies are [compas_cgal](https://github.com/compas-dev/compas_cgal)
(CGAL's straight skeleton), [shapely](https://shapely.readthedocs.io/),
[python-sat](https://pysathq.github.io/) (the MaxSAT solver for the
mountain/valley folds), SciPy and Pillow.

## Using the app

**Drawing**

- Click to add points. Click near the first point (shown in red) to close the
  polygon. Points snap to the grid you pick in the toolbar: square, triangle,
  triangle (vertical) or none.
- Drag a vertex to move it. Press on an edge to add a vertex there.
- Right-click a polygon to remove it, or right-click a vertex to remove just
  that vertex.
- Undo with Ctrl+Z. Redo with Ctrl+Y or Ctrl+Shift+Z.
- Zoom with the scroll wheel, from 25% to 1600%. Drag with the wheel pressed to
  pan. Ctrl+0 resets the view.

**Computing**

Pick what to show from the **Show** menu, which lists each method's modes in a
section of its own. It's computed right away, and again whenever you edit the
polygons. The app starts in **polygons only**, which computes nothing; pick it
again to see just the polygons.

| Mode | Shows |
|---|---|
| polygons only | just the polygons, with nothing computed |
| ***Straight skeleton method*** | |
| inside skeleton | the straight skeleton of the inside of the polygons |
| outside skeleton | the straight skeleton of everything else, including the inside of holes |
| full skeleton | both of the above |
| fold-and-cut creases | the straight skeleton method's full crease pattern, without fold directions |
| corridors | the regions the perpendiculars cut the plane into, which the book uses to prove that the creases fold flat |
| mountain/valley folds | which way to fold each crease |
| ***Disk-packing method*** | |
| disk packing | the ribbons around the polygons, and the disks packed around them |
| disk-method creases | all the creases of the disk-packing method |

In the mountain/valley mode, red creases are mountain folds and blue creases
are valley folds. Thick dashed creases are skeleton creases folding against
their default direction. Thin grey dashed lines are perpendiculars that stay
unfolded.

**Saving and opening polygons**

**File ▸ Save polygons…** (Ctrl+Shift+S) saves the closed polygons and the
grid to a JSON file. **File ▸ Open polygons…** (Ctrl+O) opens them again in
place of what's drawn, and switches to their grid. Undo takes back the
polygons, but not the grid. The file names the grid as the Grid box does, and
lists each polygon's points, in canvas pixels at 100% with the paper's top
left corner at (0, 0) and y pointing down:

```json
{
  "format": "pyrigami polygons",
  "version": 1,
  "grid": "square",
  "polygons": [
    [[300, 200], [500, 200], [500, 400], [300, 400]],
    [[600, 200], [700, 200], [650, 280]]
  ]
}
```

The coordinates are saved exactly, so points on the triangle grid stay on it.
If the grid is left out, opening the file keeps the grid you're on. To use a
file in a script, `src.polygon_file.load(path).polygons` gives the polygons
as lists of `(x, y)` points, and `.grid` gives the grid.

<!--
**Saving**

**File ▸ Save as PDF/image…** (Ctrl+S) saves what the canvas shows as a PDF, PNG or
SVG file. The files use 96 canvas pixels to the inch, so the default window
prints at 10.9 × 8.2 in, which fits on letter or A4 paper turned sideways.
Some printers may need to shrink it slightly to fit inside their margins. -->


## Disproving Conjecture 17.1.1

Conjecture 17.1.1 in the book states that given any graph, for a random
embedding of the graph, the perpendiculars in the algorithm form a
dense set in a region of the plane with probability 0.

[`experiments/conjecture_17_1_1/`](experiments/conjecture_17_1_1/) is a
disproof of Conjecture 17.1.1. It gives a 6-vertex graph and an open set of
embeddings such that for almost every embedding in it, the perpendiculars
are dense in a region of the plane. The book notes that Conjecture 17.1.3
(a random embedding has only normal corridors with probability 1) implies
Conjecture 17.1.1, so it is false too. The folder includes a written proof
([PDF](experiments/conjecture_17_1_1/PROOF.pdf)) and scripts that verify it
numerically.

The counterexample needs a vertex where five edges meet. The polygons drawn in
pyrigami can't touch, so all their vertices have two edges, and the
counterexample doesn't apply to them. Conjecture 17.1.2, which covers this
case, still stands.

## Limitations

- In the straight skeleton method, a perpendicular can keep bouncing forever.
  The app gives up after 300 bounces, which also rejects some
  shapes that need more bounces but would fold fine.
- For circular corridors, the book adds extra perpendiculars. The app doesn't
  do this. Instead it falls back to folding every crease, which can make some
  skeleton creases fold against their default direction.
- The disk-packing method doesn't assign mountain/valley folds yet, and it
  needs the polygons to lie inside the paper.
- There is no view of the folded paper.

## References

- Erik D. Demaine and Joseph O'Rourke, *Geometric Folding Algorithms:
  Linkages, Origami, Polyhedra*, Cambridge University Press, 2007, Chapter 17.
- Erik D. Demaine, Martin L. Demaine and Anna Lubiw, "Folding and Cutting
  Paper".
- Marshall Bern, Erik Demaine, David Eppstein and Barry Hayes, "A
  Disk-Packing Algorithm for an Origami Magic Trick".
- [Erik Demaine's fold-and-cut page](https://erikdemaine.org/foldcut/)
