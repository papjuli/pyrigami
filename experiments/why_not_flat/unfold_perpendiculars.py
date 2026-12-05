"""
Leave some perpendiculars of a scene unfolded, and see whether it folds flat.

The folding that Geometric Folding Algorithms gives for the straight skeleton
method (Theorem 17.1.6) may leave some perpendiculars unfolded, while
mountain_valley.assign() folds every crease. Leaving a perpendicular unfolded
is the same as leaving it out of the crease pattern, so this tries leaving
out each perpendicular, and each pair of perpendiculars starting at the same
skeleton node. For each crease pattern that still passes the fold checks, it
says whether assign() then finds mountain/valley folds that fold flat.

Run from the repository root, with the name of a scene in
src/test_fold_and_cut.py:

    python experiments/why_not_flat/unfold_perpendiculars.py "random 5"
"""

import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src import mountain_valley
from src.app import FOLD_AND_CUT, compute_creases
from src.fold_check import (folding_problems, kawasaki_problems,
                            mountain_valley_problems)
from src.test_fold_and_cut import HEIGHT, SCENES, WIDTH
from why_not_flat import assign_inputs


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "random 5"
    polygons = SCENES[name]
    inputs, _, _ = assign_inputs(polygons)
    if inputs is None:
        sys.exit("Some perpendiculars don't finish.")
    polygons, creases, defaults, width, height = inputs
    # assign() gets the skeleton arcs followed by the perpendiculars.
    skeleton = compute_creases(polygons, FOLD_AND_CUT, WIDTH, HEIGHT).skeleton
    skeleton, perpendiculars = creases[:len(skeleton)], creases[len(skeleton):]

    by_node = defaultdict(list)
    for k, perpendicular in enumerate(perpendiculars):
        by_node[perpendicular[0]].append(k)
    print(f"{len(perpendiculars)} perpendiculars from {len(by_node)} skeleton "
          f"nodes, with {', '.join(str(len(ks)) for ks in by_node.values())} "
          "perpendiculars.")

    trials = [(k,) for k in range(len(perpendiculars))]
    trials += [pair for ks in by_node.values() for pair in combinations(ks, 2)]
    passing = flat = 0
    for left_out in trials:
        kept = skeleton + [p for k, p in enumerate(perpendiculars)
                           if k not in left_out]
        if (folding_problems(polygons, kept, width, height)
                or kawasaki_problems(kept, width, height)):
            continue
        passing += 1
        folds = mountain_valley.assign(polygons, kept, defaults, width, height)
        if folds is None:
            result = "no mountain/valley folds"
        elif mountain_valley_problems(folds, width, height):
            result = "mountain/valley folds that don't fold flat"
        else:
            result = "folds flat"
            flat += 1
        print(f"leaving out {left_out}: {result}")
    print(f"Of {len(trials)} ways to leave perpendiculars out, {passing} pass "
          f"the fold checks, and {flat} of those fold flat.")


if __name__ == "__main__":
    main()
