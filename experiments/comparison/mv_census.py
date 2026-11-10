"""
Census over random polygons: how often the mountain/valley solver finds an
assignment, and how long it takes.

Each polygon is solved in its own process, killed after TIMEOUT seconds,
since the RC2 solver can't be interrupted from Python. Prints one line per
polygon ("assigned", "none" or "timeout"), then a summary.

Run from the repository root with: python experiments/comparison/mv_census.py
(or with a seed as argument to solve just that polygon).
"""

import statistics
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from shapely import Polygon

import fold_and_cut
from polygon_skeleton import MOUNTAIN_VALLEY, compute_creases
from test_fold_and_cut import HEIGHT, WIDTH, random_polygon

TIMEOUT = 60
fold_and_cut.MAX_BOUNCES = 5000  # as in census.py, so that all of them finish
SEEDS = [s for s in range(100, 300) if Polygon(random_polygon(s)).is_valid]


def solve(seed):
    t0 = time.time()
    _, _, folds, _ = compute_creases([random_polygon(seed)], MOUNTAIN_VALLEY,
                                     WIDTH, HEIGHT)
    print(seed, "assigned" if folds is not None else "none",
          f"{time.time() - t0:.1f}s", flush=True)


def census():
    results = {}  # seed -> (outcome, seconds)
    for seed in SEEDS:
        try:
            line = subprocess.run([sys.executable, __file__, str(seed)],
                                  capture_output=True, text=True, check=True,
                                  timeout=TIMEOUT).stdout.strip()
            _, outcome, seconds = line.split()   # type: ignore
            results[seed] = outcome, float(seconds[:-1])
        except subprocess.TimeoutExpired:
            line = f"{seed} timeout"
            results[seed] = "timeout", None
        print(line, flush=True)

    def outcome(name):
        return [seed for seed, (o, _) in results.items() if o == name]
    times = sorted(t for _, t in results.values() if t is not None)
    slowest = sorted(((t, seed) for seed, (_, t) in results.items()
                      if t is not None), reverse=True)[:6]
    print(f"\n{len(SEEDS)} polygons: {len(outcome('assigned'))} assigned, "
          f"{len(outcome('none'))} with no assignment, "
          f"{len(outcome('timeout'))} over {TIMEOUT} s")
    print(f"no assignment: {outcome('none')}")
    print(f"over {TIMEOUT} s: {outcome('timeout')}")
    print(f"time: median {statistics.median(times):.1f} s, 90th percentile "
          f"{times[int(0.9 * len(times))]:.1f} s, slowest "
          + ", ".join(f"{seed} ({t:.1f} s)" for t, seed in slowest))


if __name__ == "__main__":
    if len(sys.argv) > 1:
        solve(int(sys.argv[1]))
    else:
        census()
