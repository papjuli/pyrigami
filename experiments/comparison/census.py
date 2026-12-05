"""
Census over random polygons: how far the perpendiculars bounce, and whether
the crease pattern folds (ignoring the order of the layers).

Prints one line per polygon, then a summary. The bounce cap is raised to
5000; a polygon whose longest perpendicular needs more than 300 bounces would
be refused by the default cap.

Run from the repository root with: python experiments/comparison/census.py
"""

import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from shapely import Polygon

from src import fold_and_cut
from src.fold_check import folding_problems
from src.app import FOLD_AND_CUT, compute_creases
from src.test_fold_and_cut import HEIGHT, WIDTH, random_polygon

fold_and_cut.MAX_BOUNCES = 5000
DEFAULT_CAP = 300
# random_polygon crosses itself when its corners fall within half a turn of
# the centre, and CGAL crashes on those.
SEEDS = [s for s in range(100, 300) if Polygon(random_polygon(s)).is_valid]

unfinished, long, broken, longest_all, start = [], [], [], [], time.time()
for seed in SEEDS:
    t0 = time.time()
    polygons = [random_polygon(seed)]
    creases = compute_creases(polygons, FOLD_AND_CUT, WIDTH, HEIGHT)
    skeleton, perps = creases.skeleton, creases.perpendiculars
    errors = creases.errors
    if errors:
        print(seed, "cgal-error", flush=True)
        continue
    stuck = sum(not done for _, done in perps)
    longest = max(len(p) - 1 for p, done in perps if done)
    creases = skeleton + [p for p, done in perps if done]
    folds = not stuck and not folding_problems(polygons, creases,
                                               WIDTH, HEIGHT)
    print(seed, f"unfinished={stuck}", f"longest={longest}",
          f"folds={folds}", f"{time.time() - t0:.1f}s", flush=True)
    if stuck:
        unfinished.append(seed)
        continue
    longest_all.append(longest)
    if longest > DEFAULT_CAP:
        long.append((seed, longest))
    if not folds:
        broken.append(seed)

longest_all.sort()
print(f"\n{len(SEEDS)} polygons ({200 - len(SEEDS)} self-intersecting skipped)")
print(f"unfinished at {fold_and_cut.MAX_BOUNCES} bounces: {unfinished}")
print(f"finished, but need more than {DEFAULT_CAP} bounces: {long}")
print(f"fold check fails: {broken}")
print(f"longest perpendicular: median {statistics.median(longest_all)}, "
      f"90th percentile {longest_all[int(0.9 * len(longest_all))]}, "
      f"max {longest_all[-1]}")
print(f"total time {time.time() - start:.0f} s")
