"""
Save each test scene as a PDF, and report how each phase of the algorithm
went for it.

The scenes are the ones in src/test_fold_and_cut.py. Each is drawn in the
app, in mountain/valley mode on a 900 x 650 canvas as in the tests, and
saved with the app's own save code (src/canvas_export.py), so each PDF is
what the app's save button would give.

For each scene this reports, phase by phase:

  * the straight skeleton of the inside and the outside (CGAL),
  * the perpendiculars, and whether they all finish,
  * the fold checks of the whole crease pattern (src/fold_check.py),
  * the corridors and the shadow tree,
  * which way of finding mountain/valley folds worked (app.find_folds):
    the book's folding, hanging the shadow tree with every skeleton crease
    folded the default way, or one of its fallbacks,
  * and whether folding every crease, as the tests also try, works.

To tell which way find_folds() took, this records its calls to
mountain_valley.assign(), rather than repeating its logic.

Needs a display; run from the repository root, for example with Xvfb:

    xvfb-run -a venv/bin/python experiments/test_scenes/render_scenes.py
"""

import math
import re
import sys
import time
import tkinter as tk
from collections import Counter
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from shapely import Polygon, box

from src import canvas_export
from src import mountain_valley
from src.app import (CORRIDORS, FOLD_AND_CUT, INSIDE, MOUNTAIN_VALLEY, OUTSIDE,
                     SQUARE_GRID, TRIANGLE_GRID, PolygonApp, View,
                     compute_creases)
from src.fold_check import (folding_problems, kawasaki_problems,
                            mountain_valley_problems)
from src.geometry import group_holes
from src.shadow_tree import hangings, shadow_tree
from src.test_fold_and_cut import (HEIGHT, NOT_BOOK_FOLDING, NOT_FLAT_FOLDABLE,
                                   SCENES, WIDTH)

OUT_DIR = Path(__file__).resolve().parent / "pdf"
# The scenes drawn on the triangle grid; the others get the app's default.
TRIANGLE_SCENES = {"hexagon with hole", "star of David",
                   "triangle grid in line"}


class Call(NamedTuple):
    """A call to mountain_valley.assign()."""
    strict: bool  # whether the skeleton creases had to fold the default way
    creases: int  # how many polylines it was given
    folded: bool  # whether it found folds
    seconds: float


calls = []
real_assign = mountain_valley.assign


def recording_assign(*args, **kwargs):
    start = time.perf_counter()
    folds = real_assign(*args, **kwargs)
    calls.append(Call(kwargs.get("strict", False), len(args[1]),
                      folds is not None, time.perf_counter() - start))
    return folds


mountain_valley.assign = recording_assign


def length(polylines):
    return sum(math.dist(a, b) for p in polylines for a, b in zip(p, p[1:]))


def slug(name):
    return re.sub(r"\W+", "_", name).strip("_")


def plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def describe_folding(mv_calls, n_hangings):
    """Which way find_folds() took, from its calls to assign(), as
    (short, long) descriptions."""
    strict = [c for c in mv_calls if c.strict]
    loose = [c for c in mv_calls if not c.strict]
    if strict and strict[-1].folded:
        return ("book", f"worked, hanging the tree the way tried "
                        f"{len(strict)} of {n_hangings}")
    if not n_hangings:
        tried = "no shadow tree to hang"
    elif n_hangings == 1:
        tried = "failed for the only way to hang the tree"
    else:
        tried = f"failed for all {n_hangings} ways to hang the tree"
    if loose and loose[0].folded:
        return ("every crease", f"{tried}; folding every crease worked")
    if len(loose) > 1 and loose[1].folded:
        return ("hang, loose", f"{tried}; folding every crease failed; "
                               "hanging from the first vertex, allowing "
                               "skeleton creases against the default, worked")
    return ("none", f"{tried}; every fallback failed")


def analyse(name, polygons):
    """Run each phase on a scene, returning a dict of what happened."""
    r = {"name": name}
    start = time.perf_counter()
    r["polygons"] = len(polygons)
    r["corners"] = sum(map(len, polygons))
    r["holes"] = sum(len(h) for _, h in group_holes(polygons))

    # Skeleton.
    inside = compute_creases(polygons, INSIDE, WIDTH, HEIGHT)
    outside = compute_creases(polygons, OUTSIDE, WIDTH, HEIGHT)
    r["arcs"] = (len(inside.skeleton), len(outside.skeleton))
    r["skeleton errors"] = inside.errors + outside.errors

    # Perpendiculars and the crease pattern.
    creases = compute_creases(polygons, FOLD_AND_CUT, WIDTH, HEIGHT)
    perpendiculars = creases.perpendiculars
    r["perpendiculars"] = len(perpendiculars)
    r["unfinished"] = sum(not finished for _, finished in perpendiculars)
    pattern = creases.skeleton + [p for p, _ in perpendiculars]
    r["fold problems"] = folding_problems(polygons, pattern, WIDTH, HEIGHT)
    r["kawasaki problems"] = kawasaki_problems(pattern, WIDTH, HEIGHT)

    # Corridors and the shadow tree.
    corridors = compute_creases(polygons, CORRIDORS, WIDTH, HEIGHT).corridors
    paper = box(0, 0, WIDTH, HEIGHT)
    r["corridors"] = len(corridors)
    r["corridors on paper"] = sum(
        Polygon(c.rings[0], c.rings[1:]).intersection(paper).area > 1e-6
        for c in corridors)
    r["circular"] = sum(c.circular for c in corridors)
    r["shapes"] = Counter(c.shape for c in corridors)
    tree = shadow_tree(corridors)
    r["tree"] = None if tree is None else (len(tree[0]), len(tree[1]))
    ways = hangings(corridors)
    r["hangings"] = len(ways) if ways else 0

    # Mountain/valley, the way the app does it.
    calls.clear()
    mv = compute_creases(polygons, MOUNTAIN_VALLEY, WIDTH, HEIGHT)
    r["calls"] = list(calls)
    r["folding"] = describe_folding(calls, r["hangings"])
    r["folds"] = (Counter(fold for _, _, fold in mv.folds)
                  if mv.folds is not None else None)
    r["unfolded"] = (len(mv.unfolded), length(mv.unfolded))
    r["against"] = len(mv.against_default)
    r["mv problems"] = (mountain_valley_problems(mv.folds, WIDTH, HEIGHT)
                        if mv.folds is not None else None)

    # Folding every crease, as test_folding_every_crease does.
    every = compute_creases(polygons, MOUNTAIN_VALLEY, WIDTH, HEIGHT,
                            fold_every_crease=True)
    r["every folds"] = every.folds is not None
    r["every against"] = len(every.against_default)
    r["every problems"] = (mountain_valley_problems(every.folds, WIDTH, HEIGHT)
                           if every.folds is not None else None)
    r["seconds"] = time.perf_counter() - start
    return r


def render(app, name, polygons):
    """Draw the scene in the app in mountain/valley mode and save it as a
    PDF, returning the path and the app's status line."""
    app.clear()
    app.grid_var.set(TRIANGLE_GRID if name in TRIANGLE_SCENES
                     else SQUARE_GRID)
    app.mode_var.set(MOUNTAIN_VALLEY)
    app.polygons = [list(p) for p in polygons]
    app.compute_skeleton(silent=True)
    app.root.update()
    size = (app.canvas.winfo_width(), app.canvas.winfo_height())
    assert size == (WIDTH, HEIGHT), f"the canvas is {size}, not the tests'"
    path = OUT_DIR / f"{slug(name)}.pdf"
    canvas_export.save(app.canvas, str(path), skip_tags=("hover",))
    return path, app.status.cget("text")


def report(r, path, status):
    ok = lambda problems: "ok" if not problems else f"{len(problems)} problems"
    inside, outside = r["arcs"]
    shapes = ", ".join(f"{n} {shape}" for shape, n in sorted(
        r["shapes"].items(), key=lambda t: -t[1]))
    lines = [
        f"{r['name']}: {plural(r['polygons'], 'polygon')}, "
        f"{r['corners']} corners, {plural(r['holes'], 'hole')}",
        f"  skeleton        " + (
            f"{inside} arcs inside, {outside} outside"
            if not r["skeleton errors"] else
            f"CGAL failed: {r['skeleton errors']}"),
        f"  perpendiculars  {r['perpendiculars']} pieces on the paper, "
        + ("all finish" if not r["unfinished"]
           else f"{r['unfinished']} never finish"),
        f"  crease check    fold and cut {ok(r['fold problems'])}, "
        f"Kawasaki {ok(r['kawasaki problems'])}",
        f"  corridors       {r['corridors']} in the plane, "
        f"{r['corridors on paper']} on the paper: {shapes}; "
        + (f"{r['circular']} circular" if r["circular"] else "all linear"),
        f"  shadow tree     " + (
            "none (circular corridors)" if r["tree"] is None else
            "empty (no perpendiculars)" if not r["tree"][0] else
            f"{plural(r['tree'][0], 'vertex').replace('vertexs', 'vertices')}"
            f", {plural(r['tree'][1], 'segment')}, "
            f"{plural(r['hangings'], 'way')} to hang it"),
        f"  book folding    {r['folding'][1]}",
    ]
    if r["folds"] is not None:
        n_unfolded, unfolded_length = r["unfolded"]
        lines.append(
            f"  M/V folds       {r['folds']['M']} mountain and "
            f"{r['folds']['V']} valley pieces; "
            f"{n_unfolded} perpendicular pieces ({unfolded_length:.0f} px) "
            f"unfolded; {r['against']} against the default; "
            f"check {ok(r['mv problems'])}")
    else:
        lines.append("  M/V folds       none")
    lines.append(
        "  every crease    " + (
            f"folds flat, {r['every against']} skeleton pieces against the "
            f"default; check {ok(r['every problems'])}"
            if r["every folds"] else "no valid mountain/valley assignment"))
    solver = ", ".join(
        f"{'strict' if c.strict else 'loose'} {'ok' if c.folded else 'fail'}"
        f" {c.seconds:.2f}s" for c in r["calls"])
    lines += [f"  solver calls    {solver}",
              f"  app status      {status}",
              f"  pdf             {path.relative_to(OUT_DIR.parent)}",
              f"  time            {r['seconds']:.1f} s", ""]
    return "\n".join(lines)


def expectations(r):
    """How the scene disagrees with what the tests expect, if at all."""
    name = r["name"]
    wrong = []
    if r["skeleton errors"] or r["unfinished"]:
        wrong.append("skeleton or perpendiculars")
    if r["fold problems"] or r["kawasaki problems"]:
        wrong.append("crease check")
    if (r["folding"][0] == "book") == (name in NOT_BOOK_FOLDING):
        wrong.append("book folding")
    if r["every folds"] == (name in NOT_FLAT_FOLDABLE):
        wrong.append("folding every crease")
    if r["mv problems"]:
        wrong.append("M/V check")
    return wrong


def main():
    OUT_DIR.mkdir(exist_ok=True)
    root = tk.Tk()
    app = PolygonApp(root)
    # Draw on the tests' paper, smaller than the app's, with the canvas
    # showing all of it at 100%, so that the PDFs show the whole paper.
    # Pin the window's size to it, so that neither the toolbar nor a long
    # status line can widen it, which would put more than the paper in the
    # PDFs. The toolbar is cut off, which doesn't matter here.
    app.resize_paper(WIDTH, HEIGHT)
    app.view = View()
    app.canvas.configure(width=WIDTH, height=HEIGHT)
    root.update()
    root.geometry(f"{WIDTH}x{root.winfo_reqheight()}")
    results = []
    for name, polygons in SCENES.items():
        r = analyse(name, polygons)
        path, status = render(app, name, polygons)
        print(report(r, path, status), flush=True)
        results.append(r)
    root.destroy()

    print("Summary")
    header = (f"{'scene':<22} {'perps':>5} {'corridors':>10} "
              f"{'tree':>7} {'M/V found by':<13} {'unfolded':>8} "
              f"{'against':>7} {'every crease':<12}")
    print(header)
    print("-" * len(header))
    for r in results:
        corridors = f"{r['corridors'] - r['circular']}+{r['circular']}c"
        tree = "none" if r["tree"] is None else f"{r['tree'][0]}v/{r['hangings']}"
        print(f"{r['name']:<22} {r['perpendiculars']:>5} {corridors:>10} "
              f"{tree:>7} {r['folding'][0]:<13} {r['unfolded'][0]:>8} "
              f"{r['against']:>7} "
              f"{('flat, ' + str(r['every against']) + ' ag.') if r['every folds'] else 'none':<12}")
    print()
    disagreements = {r["name"]: expectations(r) for r in results}
    disagreements = {k: v for k, v in disagreements.items() if v}
    if disagreements:
        print("Disagrees with the tests' expectations:", disagreements)
    else:
        print("Every scene matches what the tests expect.")
    print(f"Total time {sum(r['seconds'] for r in results):.1f} s")


if __name__ == "__main__":
    main()
