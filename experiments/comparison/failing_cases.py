"""
A closer look at polygons with no mountain/valley assignment.

For each case, check that the crease pattern folds (ignoring the order of
the layers), and that the solver finds no layer order even without the
preferred skeleton folds, so the failure isn't down to those. Then look for
the fewest perpendiculars (one, else two) that can be left out while the
pattern still folds and passes Kawasaki's condition, and that make a valid
layer order exist.

Run from the repository root with: python experiments/comparison/failing_cases.py
"""

import sys
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src import fold_and_cut
from src import mountain_valley
from src.fold_check import folding_problems, kawasaki_problems
from src.app import FOLD_AND_CUT, compute_creases
from src.test_fold_and_cut import HEIGHT, SCENES, WIDTH, random_polygon

fold_and_cut.MAX_BOUNCES = 5000
CASES = {"random 5": SCENES["random 5"]}
CASES.update({f"seed {s}": [random_polygon(s)]
              for s in (105, 143, 200, 228, 258, 269)})

for name, polygons in CASES.items():
    result = compute_creases(polygons, FOLD_AND_CUT, WIDTH, HEIGHT)
    skeleton = result.skeleton
    perps = [p for p, _ in result.perpendiculars]
    creases = skeleton + perps
    folds = not folding_problems(polygons, creases, WIDTH, HEIGHT)
    unsat = mountain_valley.assign(polygons, creases, {}, WIDTH, HEIGHT) is None
    found = []
    for k in (1, 2):
        for drop in combinations(range(len(perps)), k):
            kept = skeleton + [p for i, p in enumerate(perps) if i not in drop]
            if (not folding_problems(polygons, kept, WIDTH, HEIGHT)
                    and not kawasaki_problems(kept, WIDTH, HEIGHT)
                    and mountain_valley.assign(polygons, kept, {},
                                               WIDTH, HEIGHT) is not None):
                found.append(drop)
        if found:
            break
    print(f"{name}: {len(perps)} perpendiculars, folds={folds}, "
          f"no layer order={unsat}, leaving out any of these makes one "
          f"exist: {found or 'none of one or two'}", flush=True)
