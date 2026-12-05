"""
A plane graph with straight edges, and its faces.

PlaneGraph takes line segments, which may cross, touch or overlap, and splits
them wherever they meet, so that its edges only meet at its vertices. Its
faces are found with half-edges: each edge is two half-edges going opposite
ways, each with its face on its left (in a frame with y up). The next
half-edge around the same face leaves the vertex a half-edge points to, as
the first one clockwise from the way back. Following them around gives the
boundary cycles: one counter-clockwise around the outside of each bounded
face, and one clockwise around the outside of each connected component. The
latter is a hole of the face around the component, or of the unbounded face.
"""

import math
from typing import NamedTuple

from shapely import LineString, Point, STRtree, get_parts, unary_union

from .geometry import point_in_polygon

GRID = 1e-6  # vertices are snapped to a grid this fine


class Face(NamedTuple):
    """A face, given by the cycles of half-edges that have it on their left."""
    outer: list | None  # counter-clockwise around it; None for the unbounded face
    holes: list  # clockwise around each of its holes


class PlaneGraph:
    """The plane graph of some line segments.

    Attributes:
        vertices: (x, y) points.
        edges: (i, j) pairs of vertex indices.
        labels: for each edge, the set of labels of the segments it lies on.
        faces: Faces, starting with the unbounded one.
        face_of: the face on the left of each half-edge.

    Edge e is made of half-edges 2e, from vertex i to vertex j, and 2e + 1,
    from j to i, so the twin of half-edge h is h ^ 1.
    """

    def __init__(self, segments, labels=None, grid=GRID):
        """Build the graph of segments, given as ((x1, y1), (x2, y2)) pairs.

        labels, if given, has a label for each segment.
        """
        if labels is None:
            labels = [None] * len(segments)
        self.grid = grid
        sources = [LineString(s) for s in segments]
        self.vertices = []
        self.edges = []
        index = {}

        def vertex(p):
            if p not in index:
                index[p] = len(self.vertices)
                self.vertices.append(p)
            return index[p]

        seen = set()
        for part in get_parts(unary_union(sources, grid_size=grid)):
            if part.geom_type != "LineString":
                continue
            coords = [(float(x), float(y)) for x, y in part.coords]
            for a, b in zip(coords, coords[1:]):
                edge = (vertex(a), vertex(b))
                if a != b and frozenset(edge) not in seen:
                    seen.add(frozenset(edge))
                    self.edges.append(edge)

        # Noding moved the vertices onto the grid, so look for the segments
        # an edge lies on with a little tolerance.
        tree = STRtree(sources)
        tol = 4 * grid
        self.labels = []
        for i, j in self.edges:
            a, b = Point(self.vertices[i]), Point(self.vertices[j])
            near = tree.query(LineString([a, b]), predicate="dwithin",
                              distance=tol)
            self.labels.append(frozenset(
                labels[k] for k in near
                if sources[k].distance(a) < tol and sources[k].distance(b) < tol))

        self.find_faces()

    @classmethod
    def from_edges(cls, vertices, edges, grid=GRID):
        """The graph with the given vertices, (x, y) points, and edges, (i, j)
        pairs of vertex indices, which must only meet at their ends.

        Unlike the constructor, this doesn't node anything, so the vertices
        stay where they are. The edges have no labels.
        """
        graph = cls.__new__(cls)
        graph.grid = grid
        graph.vertices = list(vertices)
        graph.edges = list(edges)
        graph.labels = [frozenset()] * len(graph.edges)
        graph.find_faces()
        return graph

    def find_faces(self):
        """Work out next, faces and face_of from the vertices and edges."""
        n = 2 * len(self.edges)
        around = [[] for _ in self.vertices]  # the half-edges leaving each one
        for h in range(n):
            around[self.origin(h)].append(h)
        position = {}
        for leaving in around:
            leaving.sort(key=self.angle)
            position.update((h, k) for k, h in enumerate(leaving))
        self.next = []
        for h in range(n):
            back = h ^ 1
            self.next.append(around[self.origin(back)][position[back] - 1])

        cycles = []
        cycle_of: list[int | None] = [None] * n
        for start in range(n):
            if cycle_of[start] is None:
                cycle, h = [], start
                while cycle_of[h] is None:
                    cycle_of[h] = len(cycles)
                    cycle.append(h)
                    h = self.next[h]
                cycles.append(cycle)

        parent = list(range(len(self.vertices)))

        def component(v):
            while parent[v] != v:
                parent[v] = parent[parent[v]]
                v = parent[v]
            return v

        for i, j in self.edges:
            parent[component(i)] = component(j)

        points = [self.points(cycle) for cycle in cycles]
        areas = [self.twice_area(cycle) for cycle in cycles]
        outers = [k for k in range(len(cycles)) if areas[k] > 0]
        face_index = {k: f + 1 for f, k in enumerate(outers)}
        holes = [[] for _ in range(len(outers) + 1)]
        # A hole belongs to the smallest face around it, which is a face of
        # some other component, as the components don't touch.
        smallest_first = sorted(outers, key=lambda k: areas[k])
        for k, cycle in enumerate(cycles):
            if areas[k] > 0:
                continue
            here = component(self.origin(cycle[0]))
            around_it = next(
                (o for o in smallest_first
                 if component(self.origin(cycles[o][0])) != here
                 and point_in_polygon(points[k][0], points[o])), None)
            holes[0 if around_it is None else face_index[around_it]].append(
                cycle)
        self.faces = [Face(None, holes[0])] + [
            Face(cycles[k], holes[face_index[k]]) for k in outers]

        self.face_of = [0] * n
        for f, face in enumerate(self.faces):
            for cycle in [face.outer or []] + face.holes:
                for h in cycle:
                    self.face_of[h] = f

    def origin(self, h):
        """The vertex a half-edge leaves."""
        return self.edges[h >> 1][h & 1]

    def head(self, h):
        """The vertex a half-edge points to."""
        return self.edges[h >> 1][1 - (h & 1)]

    def angle(self, h):
        """The direction of a half-edge, as an angle."""
        (x1, y1), (x2, y2) = self.vertices[self.origin(h)], self.vertices[self.head(h)]
        return math.atan2(y2 - y1, x2 - x1)

    def points(self, cycle):
        """The vertices a cycle of half-edges goes around, in order."""
        return [self.vertices[self.origin(h)] for h in cycle]

    def twice_area(self, cycle):
        """Twice the signed area a cycle goes around, in grid units squared.

        The vertices are on the grid, so this is exact: a cycle around a tree
        goes along each edge both ways and has an area of exactly zero, which
        rounding errors could otherwise turn into a tiny face.
        """
        grid = [(round(x / self.grid), round(y / self.grid))
                for x, y in self.points(cycle)]
        return sum(x1 * y2 - x2 * y1
                   for (x1, y1), (x2, y2) in zip(grid, grid[1:] + grid[:1]))

    def area(self, f):
        """The area of a bounded face."""
        face = self.faces[f]
        return (sum(self.twice_area(cycle) for cycle in [face.outer] + face.holes)
                * self.grid ** 2 / 2)
