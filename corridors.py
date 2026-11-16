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

Here the perpendiculars stop at the edge of the paper, and so do the
corridors: a wall reaching the edge of the paper counts as extending to
infinity. Such a wall might come back outside the paper, though, so a
corridor that looks linear on the paper could be circular in the plane.
"""

from typing import NamedTuple

from shapely import LineString, box, get_parts

from geometry import signed_area
from plane_graph import GRID, PlaneGraph

WALL, PAPER = "wall", "paper"

# The book's names for the shapes, by the numbers of open and closed walls.
# With no walls at all, a corridor is the whole plane.
SHAPES = {(1, 0): "half-plane", (2, 0): "strip",
          (0, 1): "punctured plane", (0, 2): "annulus", (0, 0): "plane"}


class Wall(NamedTuple):
    points: list  # along the wall; a closed wall ends where it starts
    closed: bool  # whether it cycles back to meet itself
    # The connected component of perpendiculars on the paper it is part of,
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


def find_corridors(perpendiculars, width, height):
    """The corridors that the perpendiculars, as polylines, cut the paper into.

    The paper is the width x height rectangle at the origin.
    """
    paper = box(0, 0, width, height)
    segments, labels = [], []
    for polyline in perpendiculars:
        for part in get_parts(LineString(polyline).intersection(paper)):
            if part.geom_type == "LineString":
                coords = list(part.coords)
                segments += zip(coords, coords[1:])
                labels += [WALL] * (len(coords) - 1)
    corners = [(0, 0), (width, 0), (width, height), (0, height)]
    segments += [(corners[i - 1], corners[i]) for i in range(4)]
    labels += [PAPER] * 4
    graph = PlaneGraph(segments, labels)

    def is_wall(h):
        return graph.labels[h >> 1] == {WALL}

    def on_paper_edge(v):
        x, y = graph.vertices[v]
        return min(x, y, width - x, height - y) < 2 * GRID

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
        edge of the paper, and if it never does, it goes all the way around.
        """
        breaks = [k for k, h in enumerate(cycle)
                  if not is_wall(h) or on_paper_edge(graph.origin(h))]
        if not breaks:
            points = graph.points(cycle)
            return [Wall(points + points[:1], True, component(cycle[0]))]
        cycle = cycle[breaks[0]:] + cycle[:breaks[0]]
        walls, run = [], []
        for h in cycle + [None]:
            if h is None or not is_wall(h) or on_paper_edge(graph.origin(h)):
                if run:
                    end = graph.vertices[graph.head(run[-1])]
                    walls.append(Wall(graph.points(run) + [end], False,
                                      component(run[0])))
                run = []
            if h is not None and is_wall(h):
                run.append(h)
        return walls

    # The bounded faces are the corridors; the unbounded one is off the paper.
    corridors = []
    for f, face in enumerate(graph.faces[1:], start=1):
        cycles = [face.outer] + face.holes
        neighbours = {graph.face_of[h ^ 1] - 1 for cycle in cycles
                      for h in cycle
                      if is_wall(h) and graph.face_of[h ^ 1] not in (0, f)}
        corridors.append(Corridor(
            [graph.points(cycle) for cycle in cycles],
            [wall for cycle in cycles for wall in walls_along(cycle)],
            neighbours))
    return corridors
