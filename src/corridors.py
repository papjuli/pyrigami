"""
Corridors of the straight skeleton method.

Geometric Folding Algorithms (Demaine and O'Rourke, Section 17.1.4) defines a
corridor as a region of the plane as decomposed solely by perpendiculars. A
corridor is bounded by one or two walls, made of perpendiculars, and its
shape is a strip, a half-plane, an annulus or a punctured plane. It is
linear if its walls extend to infinity, and circular if each wall cycles
back to meet itself. When all corridors are linear, the book shows that the
crease pattern folds flat, possibly leaving some perpendiculars unfolded
(Theorem 17.1.6, see shadow_tree.py); circular corridors need extra
perpendiculars, and are only handled when they are "normal" (Theorem
17.1.7).

The corridors are found in a box standing in for the plane, as the
perpendiculars are traced in it (see fold_and_cut.py): beyond it they go
straight off to infinity, so a wall reaching the edge of the box extends to
infinity. A corridor can cross the paper several times, or not at all.
"""

from typing import NamedTuple

from shapely import LineString, box, get_parts

from .geometry import signed_area
from .plane_graph import GRID, PlaneGraph

WALL, BORDER = "wall", "border"

# The book's names for the shapes, by the numbers of open and closed walls.
# With no walls at all, a corridor is the whole plane.
SHAPES = {(1, 0): "half-plane", (2, 0): "strip",
          (0, 1): "punctured plane", (0, 2): "annulus", (0, 0): "plane"}


class Wall(NamedTuple):
    points: list  # along the wall; a closed wall ends where it starts
    closed: bool  # whether it cycles back to meet itself
    # The connected component of perpendiculars it is part of,
    # numbered from 0.
    component: int


class Corridor(NamedTuple):
    rings: list  # its boundary: the outer ring, then one around each hole
    walls: list
    neighbours: set  # the corridors on the other side of its walls, by index

    @property
    def circular(self):
        """Whether some wall of it cycles back, so it can't be linear."""
        return any(wall.closed for wall in self.walls)

    @property
    def shape(self):
        """The book's name for its shape, or None if it has an odd one."""
        n_open = sum(not wall.closed for wall in self.walls)
        return SHAPES.get((n_open, len(self.walls) - n_open))

    @property
    def area(self):
        # The outer ring goes around one way and the holes the other way.
        return sum(signed_area(ring) for ring in self.rings)


def find_corridors(perpendiculars, bounds):
    """The corridors that the perpendiculars, as polylines, cut a box into.

    The box is bounds, (x0, y0, x1, y1), and its edge counts as infinity.
    """
    x0, y0, x1, y1 = bounds
    area = box(x0, y0, x1, y1)
    segments, labels = [], []
    for polyline in perpendiculars:
        for part in get_parts(LineString(polyline).intersection(area)):
            if part.geom_type == "LineString":
                coords = list(part.coords)
                segments += zip(coords, coords[1:])
                labels += [WALL] * (len(coords) - 1)
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    segments += [(corners[i - 1], corners[i]) for i in range(4)]
    labels += [BORDER] * 4
    graph = PlaneGraph(segments, labels)

    def is_wall(h):
        return graph.labels[h >> 1] == {WALL}

    def on_border(v):
        x, y = graph.vertices[v]
        return min(x - x0, y - y0, x1 - x, y1 - y) < 2 * GRID

    # The connected components of the perpendiculars.
    parent = list(range(len(graph.vertices)))

    def find(v):
        while parent[v] != v:
            parent[v] = parent[parent[v]]
            v = parent[v]
        return v

    for e, (i, j) in enumerate(graph.edges):
        if is_wall(2 * e):
            parent[find(i)] = find(j)
    numbers = {}

    def component(h):
        return numbers.setdefault(find(graph.origin(h)), len(numbers))

    def walls_along(cycle):
        """The walls along a boundary cycle.

        A wall is a run of perpendicular edges. It ends where it reaches the
        edge of the box, and if it never does, it goes all the way around.
        """
        breaks = [k for k, h in enumerate(cycle)
                  if not is_wall(h) or on_border(graph.origin(h))]
        if not breaks:
            points = graph.points(cycle)
            return [Wall(points + points[:1], True, component(cycle[0]))]
        cycle = cycle[breaks[0]:] + cycle[:breaks[0]]
        walls, run = [], []
        for h in cycle + [None]:
            if h is None or not is_wall(h) or on_border(graph.origin(h)):
                if run:
                    end = graph.vertices[graph.head(run[-1])]
                    walls.append(Wall(graph.points(run) + [end], False,
                                      component(run[0])))
                run = []
            if h is not None and is_wall(h):
                run.append(h)
        return walls

    # The bounded faces are the corridors; the unbounded one is off the box.
    corridors = []
    for f, face in enumerate(graph.faces[1:], start=1):
        assert face.outer is not None  # only the unbounded face lacks one
        cycles = [face.outer] + face.holes
        neighbours = {graph.face_of[h ^ 1] - 1 for cycle in cycles
                      for h in cycle
                      if is_wall(h) and graph.face_of[h ^ 1] not in (0, f)}
        corridors.append(Corridor(
            [graph.points(cycle) for cycle in cycles],
            [wall for cycle in cycles for wall in walls_along(cycle)],
            neighbours))
    return corridors
