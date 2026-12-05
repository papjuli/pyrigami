"""
The disk-packing method for fold-and-cut.

Bern, Demaine, Eppstein and Hayes found a second way to fold the paper so
that one straight cut cuts out exactly the edges of the polygons. Unlike the
straight skeleton method (see fold_and_cut.py), it works for every shape,
at the price of many more creases. Geometric Folding Algorithms (Demaine and
O'Rourke, Section 17.2) describes it in seven steps, with a correction to
the original papers:

  1. Offset each polygon by a small eps to both sides, thickening its edges
     into a ribbon 2 eps wide.
  2. Pack disks into the paper outside the ribbons: a disk centred at every
     corner of the ribbons and the paper, disks centred along their edges,
     covering them, and more disks until every gap between the disks has
     three or four sides.
  3. Join the centres of touching disks. This cuts the paper outside the
     ribbons into triangles and quadrangles.
  4. Fold each triangle and quadrangle by itself into a molecule (see
     Molecule), which brings its edges onto a line, its base.
  5. Glue the molecules together, with all their bases on a line. Each
     ribbon hangs 2 eps down from the molecules inside its polygon to the
     ones outside, so the polygon's edges, in the middle of the ribbon, are
     eps above those.
  6. Sink-fold the molecules outside the polygons in half, again and again,
     until they're less than eps high, so that they keep below the cut.
  7. Polygons nested inside others end up higher, at odd multiples of eps.
     Folding at the even multiples between them brings them onto one line.

The disks are what make this work. A molecule's perpendicular creases meet
its edges where the disks touch, so they carry on straight into the next
molecule and across the ribbons, and end there, instead of going on
bouncing around as the straight skeleton method's can.

disk_method() works out all the creases and which ones fold. It doesn't
work out which way: the book reads the mountains and valleys off the way it
glues the molecules together in steps 5 to 7, which isn't done here.
fold_check.folding_problems() checks the creases by folding them all,
ignoring the order of the layers.

Here the polygons have to be inside the paper, not touching its edge, and
the paper's edge has no ribbon. Polygons can't touch each other anyway, so
the graph of cuts is a set of separate polygons, which the book handles in
Section 17.2.7.2.
"""

import math
from itertools import combinations
from typing import NamedTuple

import numpy as np
from scipy.optimize import minimize
from shapely import Polygon

from .geometry import group_holes, nesting_depths, signed_area
from .plane_graph import PlaneGraph

# Disks that aren't meant to touch keep at least this fraction of the
# smaller one's radius between them, and the corner disks keep this
# fraction of the distance to the other edges, so the ribbons have room.
GAP_MARGIN = 0.1
# How near two disks have to be to count as touching, as a fraction of the
# sum of their radii.
TOUCH_TOL = 1e-9
# Disks added to the gaps that don't touch keep at least this fraction of
# the smaller one's radius between them. Disks that nearly touch would make
# molecules with creases too short to fold, or to check.
CLEARANCE = 0.02
# Molecules are sink-folded until they're at most this many eps high.
SINK_HEIGHT = 0.9
# Sink folds keep at least this fraction of the spacing between them away
# from the heights where a molecule's sections change shape.
SINK_SPACING = 0.2
MAX_ROUNDS = 200  # of adding disks to the gaps with too many sides
# A quadrangle molecule whose diagonals become active at this fraction of
# the way up to its incircle's centre, or nearer, folds as if both did at
# the top.
DEGENERATE = 1e-7

# The kinds of creases.
EDGE = "molecule edge"  # between molecules, and along the ribbons
BISECTOR = "bisector"  # of a molecule's corner, or of a polygon's
ACTIVE_PATH = "active path"  # across a quadrangle molecule
PERPENDICULAR = "perpendicular"  # to a molecule's edge, or a polygon's
SINK = "sink fold"


class Disk(NamedTuple):
    centre: tuple
    radius: float


class Region(NamedTuple):
    """One of the regions the polygons cut the paper into, as packed."""
    area: Polygon  # the region without the ribbons around it
    # How many polygons it's inside: 0 for the region outside them all.
    depth: int
    disks: list  # the ones along its edges first
    boundary: int  # how many disks are along its edges
    edges: list  # the pairs of indices of disks that touch
    molecules: list
    # The heights at which each molecule is sink-folded, see sink_levels().
    sink_levels: list


class DiskMethod(NamedTuple):
    """The result of disk_method()."""
    eps: float  # half the width of the ribbons
    ribbons: list  # the ribbon around each polygon, as a shapely Polygon
    regions: list
    creases: list  # (polyline, kind) pairs for all the creases that fold
    depth: int  # how deep the polygons nest: 1 if none is inside another


def disk_method_problem(polygons, width, height):
    """Why disk_method() can't cut out the polygons, or None.

    It needs them inside the width x height paper at the origin, not
    touching its edge. (The book handles polygons touching it by cutting
    along the paper's edge too, which isn't done here.)
    """
    for i, poly in enumerate(polygons):
        if not all(0 < x < width and 0 < y < height for x, y in poly):
            return (f"Polygon #{i + 1} isn't inside the paper, which the "
                    "disk-packing method needs.")
    return None


def disk_method(polygons, width, height):
    """The creases that cut out the polygons on the width x height paper at
    the origin, by the disk-packing method. Returns a DiskMethod.

    The polygons must not touch each other or the paper's edge (see
    geometry.find_polygon_problem and disk_method_problem).
    """
    paper = [(0.0, 0.0), (float(width), 0.0), (float(width), float(height)),
             (0.0, float(height))]
    rings = [paper] + [[(float(x), float(y)) for x, y in poly]
                       for poly in polygons]
    radii = vertex_radii(rings)
    spans = edge_spans(rings, radii)
    depths = nesting_depths(polygons)
    deepest = max(depths) + 1
    # The side of each polygon its inside is on: 1 for the left, -1 for the
    # right (in a frame with y up). The paper has no ribbon to offset.
    inside = [0] + [1 if signed_area(ring) > 0 else -1 for ring in rings[1:]]

    # Each region's rings, outer one first, as (ring index, side facing the
    # region) pairs, and its depth. As in compute_creases() in app.py,
    # group_holes() gives the regions inside the polygons, and with the
    # paper around them all, the regions outside.
    layout = [([outer + 1] + [h + 1 for h in holes], depths[outer] + 1)
              for outer, holes in group_holes(polygons)]
    layout += [([outer] + holes, 0 if outer == 0 else depths[outer - 1] + 1)
               for outer, holes in group_holes(rings)]
    layout = [([(k, inside[k] if i == 0 else -inside[k])
                for i, k in enumerate(ks)], depth) for ks, depth in layout]

    def boundary(k, side):
        return side_disks(rings[k], radii[k], spans[k], side)

    eps = ribbon_eps([[boundary(k, side) for k, side in sides]
                      for sides, _ in layout])

    regions = []
    for sides, depth in layout:
        disks, edges, gaps = pack_region(
            [[Disk(tuple(map(float, centre + eps * shift)),
                   float(radius + eps * growth))
              for centre, radius, shift, growth in boundary(k, side)]
             for k, side in sides])
        molecules = [Molecule([disks[i].centre for i in gap],
                              [disks[i].radius for i in gap]) for gap in gaps]
        # All but the deepest regions keep below the cut by sink folds.
        levels = [sink_levels(m, eps) if depth < deepest else []
                  for m in molecules]
        offsets = [offset_ring(rings[k], side, eps) for k, side in sides]
        regions.append(Region(
            Polygon(offsets[0], offsets[1:]), depth, disks,
            sum(len(boundary(k, side)) for k, side in sides), edges,
            molecules, levels))

    creases = []
    for region in regions:
        creases += [([region.disks[i].centre, region.disks[j].centre], EDGE)
                    for i, j in region.edges if j >= region.boundary]
        for molecule, levels in zip(region.molecules, region.sink_levels):
            creases += [([a, b], kind) for a, b, kind in molecule.creases]
            creases += [(closed(ring), SINK) for level in levels
                        for ring in molecule.contours(level)]
    for k in range(1, len(rings)):
        creases += ribbon_creases(rings[k], radii[k], spans[k], eps)
        # The ribbon folds back where it meets the molecules outside its
        # polygon, and in step 7, where it meets the ones inside, unless
        # its polygon is one of the deepest.
        creases.append((closed(offset_ring(rings[k], -inside[k], eps)), EDGE))
        if depths[k - 1] + 1 < deepest:
            creases.append((closed(offset_ring(rings[k], inside[k], eps)),
                            EDGE))
    ribbons = [Polygon(offset_ring(ring, -side, eps))
               .difference(Polygon(offset_ring(ring, side, eps)))
               for ring, side in zip(rings[1:], inside[1:])]
    return DiskMethod(eps, ribbons, regions, creases, deepest)


def sink_folds(height, eps):
    """How many times a molecule this high needs to be sink-folded in half
    to be at most SINK_HEIGHT * eps high."""
    return max(0, math.ceil(math.log2(height / (SINK_HEIGHT * eps))))


def sink_levels(molecule, eps):
    """The heights at which to sink-fold a molecule, to get it at most
    SINK_HEIGHT * eps high.

    The book halves its height again and again, so folding k times folds
    it at the multiples of its height / 2^k. Folds near the heights where
    its sections change shape, its active path and its peaks, would make
    tiny creases, so this may halve a height a little above its top
    instead, which works just as well.
    """
    levels = []
    for stretch in np.linspace(1, 1.5, 51):
        top = molecule.height * stretch
        steps = 2 ** sink_folds(top, eps)
        spacing = top / steps
        levels = [j * spacing for j in range(1, steps)]
        if all(abs(level - h) >= SINK_SPACING * spacing
               for level in levels for h in molecule.critical):
            break
    return levels


def closed(points):
    return [tuple(p) for p in points] + [tuple(points[0])]


# --- packing disks along the edges ---------------------------------------
#
# The rings are the paper's edge, then the polygons. Edge j of a ring runs
# from its point j to point j + 1.


def ring_edges(rings):
    """All the rings' edges as an array of (x1, y1, x2, y2) rows, and for
    each, the (ring, edge) it is."""
    segments, owners = [], []
    for k, ring in enumerate(rings):
        for j in range(len(ring)):
            segments.append((*ring[j], *ring[(j + 1) % len(ring)]))
            owners.append((k, j))
    return np.array(segments, dtype=float), owners


def segment_distances(points, segments):
    """The distance from each of the points, an N x 2 array, to each of the
    segments, an M x 4 array, as an N x M array."""
    p = np.asarray(points, dtype=float)[:, None, :]
    a, b = segments[None, :, :2], segments[None, :, 2:]
    ab = b - a
    t = np.clip(((p - a) * ab).sum(-1) / (ab * ab).sum(-1), 0, 1)
    d = p - (a + t[..., None] * ab)
    return np.hypot(d[..., 0], d[..., 1])


def vertex_radii(rings):
    """The radius of the disk at each corner of the rings, as a list for
    each ring.

    The book takes half the distance from the corner to the nearest edge
    not at it, which keeps the disks apart. This takes a little less, to
    keep them clear of each other by GAP_MARGIN.
    """
    segments, owners = ring_edges(rings)
    index = {owner: i for i, owner in enumerate(owners)}
    distances = segment_distances([p for ring in rings for p in ring],
                                  segments)
    radii, row = [], 0
    for k, ring in enumerate(rings):
        radii.append([])
        for j in range(len(ring)):
            d = distances[row].copy()
            d[[index[k, j], index[k, j - 1 if j else len(ring) - 1]]] = np.inf
            radii[-1].append((1 - GAP_MARGIN) / 2 * float(d.min()))
            row += 1
    return radii


def edge_spans(rings, radii):
    """The disks along each edge between the corner disks, as a list of
    (start, end) spans of each disk's diameter along the edge, measured
    from its start, for each edge of each ring.

    As in the book, an edge first gets a single disk covering all of it
    between the corner disks, and if that comes too near another disk or
    edge, the span is split in half, and each half is tried again.
    """
    segments, owners = ring_edges(rings)
    # The disks so far, starting with the corner disks, and what each is:
    # ("corner", ring, corner) or ("edge", ring, edge).
    centres = [p for ring in rings for p in ring]
    sizes = [r for row in radii for r in row]
    kinds = [("corner", k, j) for k, ring in enumerate(rings)
             for j in range(len(ring))]
    spans = [[[] for _ in ring] for ring in rings]
    for g, (k, j) in enumerate(owners):
        n = len(rings[k])
        start, end = np.array(rings[k][j]), np.array(rings[k][(j + 1) % n])
        length = math.dist(start, end)
        u = (end - start) / length
        others = np.delete(segments, g, axis=0)
        # The disks at its ends and along it touch the disks next to them.
        neighbours = {("corner", k, j), ("corner", k, (j + 1) % n),
                      ("edge", k, j)}

        def fits(centre, radius):
            if segment_distances([centre], others).min() < (1 + GAP_MARGIN) * radius:
                return False
            keep = [i for i, kind in enumerate(kinds) if kind not in neighbours]
            c = np.array(centres, dtype=float)[keep]
            r = np.array(sizes)[keep]
            gaps = np.hypot(*(c - centre).T) - r - radius
            return bool(np.all(gaps >= GAP_MARGIN * np.minimum(r, radius)))

        def place(a, b):
            centre, radius = start + (a + b) / 2 * u, (b - a) / 2
            if fits(centre, radius):
                spans[k][j].append((a, b))
                centres.append(tuple(centre))
                sizes.append(radius)
                kinds.append(("edge", k, j))
            elif b - a < 1e-9 * length:
                raise RuntimeError("couldn't fit disks along an edge")
            else:
                place(a, (a + b) / 2)
                place((a + b) / 2, b)

        place(radii[k][j], length - radii[k][(j + 1) % n])
    return spans


# --- the ribbons ----------------------------------------------------------


def ring_frame(ring):
    """The geometry of a ring: its points, its edges' unit directions,
    lengths and unit normals on their left (in a frame with y up), and for
    each corner, where offsetting the ring by 1 to the left moves it."""
    p = np.array(ring, dtype=float)
    e = np.roll(p, -1, axis=0) - p
    lengths = np.hypot(e[:, 0], e[:, 1])
    u = e / lengths[:, None]
    normals = np.column_stack([-u[:, 1], u[:, 0]])
    before = np.roll(normals, 1, axis=0)
    miters = (before + normals) / (1 + (before * normals).sum(1))[:, None]
    return p, u, lengths, normals, miters


def offset_ring(ring, side, eps):
    """The ring offset by eps to the given side: 1 for left, -1 for right."""
    p, _, _, _, miters = ring_frame(ring)
    return [tuple(map(float, q)) for q in p + side * eps * miters]


def side_disks(ring, radii, spans, side):
    """The disks along one side of a ring's ribbon, in order around it, as
    (centre, radius, shift, growth) tuples: offsetting the ring by eps
    moves the centre to centre + eps * shift and makes the radius
    radius + eps * growth.

    The side is 1 for the left, -1 for the right, or 0 for the paper's
    edge, which has no ribbon. This is the book's splitting of the disks:
    each one along an edge splits into two halves, one on each side of the
    ribbon, and each corner disk splits into two, with radii that keep
    them touching the halves next to them. So both sides of the ribbon have
    the disks touching at the same places along it.
    """
    p, u, _, normals, miters = ring_frame(ring)
    disks = []
    for j in range(len(p)):
        disks.append((p[j], radii[j], side * miters[j],
                      -side * float(miters[j] @ u[j])))
        for a, b in spans[j]:
            disks.append((p[j] + (a + b) / 2 * u[j], (b - a) / 2,
                          side * normals[j], 0.0))
    return disks


def ribbon_eps(regions):
    """The offset for the ribbons: half the most that the disks along the
    edges of each region allow.

    For each region, regions has the disks along each of its rings, as
    side_disks() gives them. The disks that shrink as the ribbons widen
    must keep their radii, and the disks that don't touch must keep apart.
    This keeps at least half of each.
    """
    bound = math.inf
    for rings in regions:
        disks = [disk for ring in rings for disk in ring]
        centres = np.array([d[0] for d in disks], dtype=float)
        radii = np.array([d[1] for d in disks])
        shifts = np.array([d[2] for d in disks], dtype=float)
        growths = np.array([d[3] for d in disks])
        shrinking = growths < 0
        if shrinking.any():
            bound = min(bound, float((radii[shrinking]
                                      / (-2 * growths[shrinking])).min()))
        # Those next to each other along a ring keep touching.
        apart = np.triu(np.ones((len(disks), len(disks)), dtype=bool), 1)
        start = 0
        for ring in rings:
            ids = np.arange(start, start + len(ring))
            apart[ids, np.roll(ids, -1)] = apart[np.roll(ids, -1), ids] = False
            start += len(ring)
        # The gap between two disks narrows by at most rate * eps.
        d = centres[:, None] - centres[None]
        gaps = np.hypot(d[..., 0], d[..., 1]) - radii[:, None] - radii[None]
        s = shifts[:, None] - shifts[None]
        rates = np.hypot(s[..., 0], s[..., 1]) + growths[:, None] + growths[None]
        narrowing = apart & (rates > 0)
        if narrowing.any():
            bound = min(bound, float((gaps[narrowing]
                                      / (2 * rates[narrowing])).min()))
    return bound


def ribbon_creases(ring, radii, spans, eps):
    """The creases across a polygon's ribbon: (polyline, kind) pairs.

    In the folded state, the ribbon hangs from the molecules on one side
    and folds back where their edges do: at each corner of theirs, and
    where their perpendiculars meet them. So perpendiculars cross it at
    each centre of a disk along an edge, and where two disks touch, and
    the polygon's bisectors cross it at its corners.
    """
    p, u, _, normals, miters = ring_frame(ring)
    creases = []
    for j in range(len(p)):
        creases.append(([tuple(p[j] + eps * miters[j]),
                         tuple(p[j] - eps * miters[j])], BISECTOR))
        for x in [radii[j]] + [x for a, b in spans[j] for x in ((a + b) / 2, b)]:
            q = p[j] + x * u[j]
            creases.append(([tuple(q + eps * normals[j]),
                             tuple(q - eps * normals[j])], PERPENDICULAR))
    return [([tuple(map(float, a)) for a in line], kind)
            for line, kind in creases]


# --- filling the gaps -----------------------------------------------------


def pack_region(rings):
    """Add disks to a region until every gap between them is a triangle or
    a convex quadrangle.

    rings holds the disks along the region's edges: for its outer edge,
    then for each hole, a list of Disks in order along it, each touching
    the next. Returns (disks, edges, gaps): all the disks, the given ones
    first; the pairs (i, j), i < j, of indices of disks that touch; and
    the gaps, as the indices of the disks around each, counter-clockwise
    (in a frame with y up).

    The book fills a gap with more than four sides by putting the largest
    disk that fits into it, which touches three of the disks around it and
    splits it into three gaps. A quadrangle that isn't convex is split the
    same way, as its molecule wouldn't fold. The gaps are the faces of the
    graph joining the centres of touching disks (see plane_graph.py), in
    which a hole that no disk joins to the rest yet is a hole of a face.
    """
    disks = [disk for ring in rings for disk in ring]
    edges = set()
    holes = []
    start = 0
    for k, ring in enumerate(rings):
        ids = list(range(start, start + len(ring)))
        edges.update((min(a, b), max(a, b)) for a, b in zip(ids, ids[1:] + ids[:1]))
        if k:
            holes.append(set(ids))
        start += len(ring)

    for _ in range(MAX_ROUNDS):
        centres = np.array([d.centre for d in disks], dtype=float)
        radii = np.array([d.radius for d in disks])
        graph = PlaneGraph.from_edges(map(tuple, centres), sorted(edges))
        gaps, crowded = [], []
        for face in graph.faces[1:]:
            assert face.outer is not None  # only the unbounded face lacks one
            cycles = [[graph.origin(h) for h in cycle]
                      for cycle in [face.outer] + face.holes]
            if not face.holes and any(set(cycles[0]) <= h for h in holes):
                continue  # the inside of a hole
            (gaps if is_molecule(cycles, centres) else crowded).append(cycles)
        if not crowded:
            return disks, sorted(edges), [cycles[0] for cycles in gaps]
        for cycles in crowded:
            centre, radius = largest_disk(cycles, centres, radii, edges)
            new = len(disks)
            disks.append(Disk((float(centre[0]), float(centre[1])), float(radius)))
            for i in {i for cycle in cycles for i in cycle}:
                if (abs(math.dist(centre, centres[i]) - radius - radii[i])
                        <= TOUCH_TOL * (radius + radii[i])):
                    edges.add((i, new))
    raise RuntimeError(f"gaps still have too many sides after {MAX_ROUNDS} "
                       "rounds of adding disks")


def is_molecule(cycles, centres):
    """Whether a face of the graph of touching disks, given by its cycles of
    disks (see pack_region), is a triangle or a convex quadrangle."""
    if len(cycles) > 1 or len(set(cycles[0])) != len(cycles[0]):
        return False
    if len(cycles[0]) == 3:
        return True
    if len(cycles[0]) != 4:
        return False
    p = centres[cycles[0]]
    e = np.roll(p, -1, axis=0) - p
    f = np.roll(e, -1, axis=0)
    cross = e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]
    return bool(np.all(cross > 1e-9 * np.hypot(*e.T) * np.hypot(*f.T)))


def inside_ring(points, ring):
    """Whether each of the points, an N x 2 array, is inside the ring, an
    M x 2 array, by the even-odd rule."""
    x, y = points[:, :1], points[:, 1:]
    x1, y1 = ring[:, 0], ring[:, 1]
    x2, y2 = np.roll(x1, -1), np.roll(y1, -1)
    with np.errstate(divide="ignore", invalid="ignore"):
        crossing = ((y1 > y) != (y2 > y)) & (x < x1 + (y - y1) * (x2 - x1) / (y2 - y1))
    return crossing.sum(axis=1) % 2 == 1


def largest_disk(cycles, centres, radii, edges):
    """The largest disk, near enough, that fits into a gap, touching three
    of the disks around it, as (centre, radius).

    The gap is inside its first cycle of disks and outside the others (see
    pack_region), and edges are the pairs of disks that touch. Its largest
    disk is centred where the clearance, the distance to the nearest disk,
    is greatest. This looks for that on a grid, finer and finer until it
    finds a place, and then for the disk touching three of the disks
    nearest it (see touching_disk).
    """
    ids = sorted({i for cycle in cycles for i in cycle})
    c, r = centres[ids], radii[ids]
    position = {i: k for k, i in enumerate(ids)}
    touching = {(position[i], position[j]) for i, j in edges
                if i in position and j in position}
    rings = [centres[cycle] for cycle in cycles]
    low, high = rings[0].min(axis=0), rings[0].max(axis=0)
    size = float((high - low).max())

    def clearance(points):
        best = np.full(len(points), np.inf)
        for chunk in range(0, len(c), 256):
            d = points[:, None] - c[None, chunk:chunk + 256]
            best = np.minimum(best, (np.hypot(d[..., 0], d[..., 1])
                                     - r[chunk:chunk + 256]).min(axis=1))
        return best

    def inside(points):
        result = inside_ring(points, rings[0])
        for ring in rings[1:]:
            result &= ~inside_ring(points, ring)
        return result

    for n in (24, 48, 96, 192, 384):
        step = size / n
        xs = np.arange(low[0] + step / 2, high[0], step)
        ys = np.arange(low[1] + step / 2, high[1], step)
        points = np.stack(np.meshgrid(xs, ys), axis=-1).reshape(-1, 2)
        if not len(points):
            continue
        points = np.concatenate([points[k:k + 4096][inside(points[k:k + 4096])]
                                 for k in range(0, len(points), 4096)])
        if not len(points):
            continue
        clear = np.concatenate([clearance(points[k:k + 4096])
                                for k in range(0, len(points), 4096)])
        if clear.max() <= 0:
            continue
        start = points[np.argmax(clear)]
        disk = touching_disk(start, c, r, touching, inside)
        if disk is None:
            # Climb to the top of the clearance first.
            simplex = [start, start + (step / 2, 0), start + (0, step / 2)]
            climbed = minimize(lambda q: -clearance(q[None])[0], start,
                               method="Nelder-Mead",
                               options={"initial_simplex": simplex,
                                        "xatol": 1e-9 * size,
                                        "fatol": 1e-9 * size})
            disk = touching_disk(climbed.x, c, r, touching, inside)
        if disk is not None:
            return disk
    raise RuntimeError("couldn't fit a disk into a gap")


def touching_disk(point, c, r, touching, inside):
    """A disk in a gap near a point, as (centre, radius), or None.

    The disks around the gap have centres c and radii r, touching holds
    the pairs of them that touch, by index, and inside tells whether points
    are inside the gap. The disk is the largest that touches three of the
    five disks nearest to the point, from outside, if it keeps clear of the
    others by CLEARANCE. Near a disk that would touch four, it doesn't, so
    it is a smaller disk touching just two. Two that don't touch each other
    are better, as that splits the gap in two. Otherwise it goes into the
    corner between two that touch, which cuts off a triangle and leaves a
    gap of a different shape.
    """
    point = np.asarray(point, dtype=float)

    def touches(centre, radius):
        """Which disks the disk touches, or None if it doesn't fit or
        nearly touches one."""
        if radius <= 0 or not inside(centre[None])[0]:
            return None
        gaps = np.hypot(*(centre - c).T) - r - radius
        touch = np.abs(gaps) <= TOUCH_TOL * (r + radius)
        if np.any(gaps[~touch] < CLEARANCE * np.minimum(r[~touch], radius)):
            return None
        return touch

    near = np.argsort(np.hypot(*(point - c).T) - r)[:5]
    best = None
    for i, j, k in combinations(near, 3):
        for centre, radius in apollonius(c[i], r[i], c[j], r[j], c[k], r[k]):
            if ((best is None or radius > best[1])
                    and touches(centre, radius) is not None):
                best = (centre, radius)
    if best is not None:
        return best
    room = float((np.hypot(*(point - c).T) - r).min())
    best_rank = None
    for i, j in combinations(near[:4], 2):
        apart = (min(i, j), max(i, j)) not in touching
        for shrink in (0.9, 0.75, 0.5, 0.3):
            radius = shrink * room
            for centre in circle_crossings(c[i], r[i] + radius,
                                           c[j], r[j] + radius):
                rank = (apart, radius)
                if ((best_rank is None or rank > best_rank)
                        and touches(centre, radius) is not None):
                    best, best_rank = (centre, radius), rank
    return best


def circle_crossings(c1, r1, c2, r2):
    """The points where the circles around c1 and c2 of radii r1 and r2
    cross."""
    c1, c2 = np.asarray(c1, dtype=float), np.asarray(c2, dtype=float)
    d = math.dist(c1, c2)
    if d == 0 or d > r1 + r2 or d < abs(r1 - r2):
        return []
    along = (r1 * r1 - r2 * r2 + d * d) / (2 * d)
    across = math.sqrt(max(r1 * r1 - along * along, 0))
    u = (c2 - c1) / d
    base = c1 + along * u
    return [base + across * np.array([-u[1], u[0]]),
            base - across * np.array([-u[1], u[0]])]


def apollonius(c1, r1, c2, r2, c3, r3):
    """The circles touching three circles from outside, as a list of
    (centre, radius) pairs. Some radii may be negative: those circles
    touch them from inside."""
    c1 = np.asarray(c1, dtype=float)
    p = np.array([c2, c3], dtype=float) - c1
    rs = np.array([r2, r3], dtype=float)
    # With its centre at c1 + q and radius s - r1, the circle has
    # |q| = s and |q - p_i| = s + r_i - r1. Subtracting the squares of the
    # first from the others leaves two linear equations in q and s.
    a = np.column_stack([2 * p, 2 * (rs - r1)])
    b = (p * p).sum(axis=1) - (rs - r1) ** 2
    v, *_ = np.linalg.lstsq(a, b, rcond=None)
    n = np.cross(a[0], a[1])
    if not np.any(n):
        return []
    n /= np.linalg.norm(n)
    # The solutions are v + t n, with |q| = s.
    qa = n[:2] @ n[:2] - n[2] ** 2
    qb = v[:2] @ n[:2] - v[2] * n[2]
    qc = v[:2] @ v[:2] - v[2] ** 2
    if abs(qa) < 1e-12:
        ts = [-qc / (2 * qb)] if qb else []
    else:
        disc = qb * qb - qa * qc
        if disc < -1e-9 * (qb * qb + abs(qa * qc)):
            return []
        root = math.sqrt(max(disc, 0))
        ts = [(-qb + root) / qa, (-qb - root) / qa]
    return [(c1 + v[:2] + t * n[:2], float(v[2] + t * n[2] - r1)) for t in ts]


# --- molecules ------------------------------------------------------------


def touch(c1, r1, c2, r2):
    """Where two touching disks touch."""
    return tuple(map(float, (np.multiply(r2, c1) + np.multiply(r1, c2))
                     / (r1 + r2)))


def incircle(corners):
    """The centre and radius of a triangle's incircle."""
    a, b, c = np.asarray(corners, dtype=float)
    la, lb, lc = math.dist(b, c), math.dist(c, a), math.dist(a, b)
    area = abs((b - a)[0] * (c - a)[1] - (b - a)[1] * (c - a)[0]) / 2
    return (la * a + lb * b + lc * c) / (la + lb + lc), 2 * area / (la + lb + lc)


def quad_incircle(corners):
    """The centre and radius of the circle touching all four sides of a
    convex quadrangle, counter-clockwise, that has one."""
    corners = np.asarray(corners, dtype=float)
    e = np.roll(corners, -1, axis=0) - corners
    u = e / np.hypot(*e.T)[:, None]
    inward = np.column_stack([-u[:, 1], u[:, 0]])
    # inward . (centre - corner) = radius, for every side.
    (x, y, radius), *_ = np.linalg.lstsq(
        np.column_stack([inward, -np.ones(4)]), (inward * corners).sum(axis=1),
        rcond=None)
    return np.array([x, y]), float(radius)


class Molecule:
    """A triangle or quadrangle of touching disks, folded as in Figure 17.17.

    In the folded state the molecule's edges lie on its base, and each
    point of it is at some height above. Its creases are the bisectors of
    its corners, running up to its peaks, and perpendiculars from the peaks
    down to its edges, which they meet where the disks touch.

    A triangle folds into a rabbit ear. The bisectors of its corners meet
    at the centre of its incircle, which touches its edges where the disks
    do. A point's height is its distance from the nearest edge.

    A quadrangle around a gap has an incircle too, as its opposite sides
    add up to the same, but that touches its edges somewhere else. So it
    folds into Lang's universal molecule (Section 16.8). Moving its edges
    in by h shrinks it towards the incircle's centre, and the disks shrink
    with it: each one's radius by how far the points where the incircle
    touches the edges get nearer its corner. The disks along the edges keep
    touching, while those at the ends of one diagonal get nearer to each
    other, until they touch, at some height h. There the shrunk quadrangle
    splits along that diagonal, the active path, into two triangles of
    touching disks, which fold into rabbit ears on top. If neither
    diagonal touches before the quadrangle shrinks to a point, the
    molecule is the four-cornered rabbit ear.

    Attributes:
        corners: the centres of its disks, counter-clockwise (y up).
        radii: their radii.
        creases: (a, b, kind) for each crease.
        height: how high its highest point is.
        critical: the heights where its sections change shape: its peaks,
            and its active path, if it has one.
    """

    def __init__(self, corners, radii):
        self.corners = [tuple(map(float, p)) for p in corners]
        self.radii = [float(r) for r in radii]
        c, r = np.array(self.corners), np.array(self.radii)
        n = len(c)
        touches = [touch(c[i], r[i], c[(i + 1) % n], r[(i + 1) % n])
                   for i in range(n)]
        # The molecule's horizontal sections are its corners shrunk towards
        # a centre, given as (corners, centre, distance to the edges,
        # height at the bottom) for each part.
        if n == 3:
            centre, inradius = incircle(c)
            self.split = None
        else:
            centre, inradius = quad_incircle(c)
            self.split = active_path(c, r, centre, inradius)
        if self.split is None:
            p = tuple(map(float, centre))
            self.creases = ([(p, tuple(q), BISECTOR) for q in self.corners]
                            + [(p, t, PERPENDICULAR) for t in touches])
            self.parts = [(c, centre, inradius, 0.0)]
            self.height = inradius
            self.critical = [inradius]
            return

        # Renumber the corners so the active path runs from corner 0 to 2.
        s, first = self.split
        order = [(first + i) % 4 for i in range(4)]
        c, r = c[order], r[order]
        touches = [touches[i] for i in order]
        tangents = ((centre - c) * (np.roll(c, -1, axis=0) - c)).sum(axis=1)
        tangents /= np.hypot(*(np.roll(c, -1, axis=0) - c).T)
        inset = centre + (c - centre) * (1 - s)
        shrunk = r - s * tangents  # the radii of the shrunk disks
        bottom = s * inradius
        halves = [inset[[0, 1, 2]], inset[[2, 3, 0]]]
        (centre1, inradius1), (centre2, inradius2) = map(incircle, halves)
        middle = touch(inset[0], shrunk[0], inset[2], shrunk[2])
        p = [tuple(map(float, q)) for q in (*c, *inset, centre1, centre2)]
        c0, c1, c2, c3, i0, _, i2, _, top1, top2 = p
        self.creases = [
            (c0, i0, BISECTOR), (c2, i2, BISECTOR),
            # These run straight on, through the shrunk corners.
            (c1, top1, BISECTOR), (c3, top2, BISECTOR),
            (i0, top1, BISECTOR), (i2, top1, BISECTOR),
            (i2, top2, BISECTOR), (i0, top2, BISECTOR),
            (i0, i2, ACTIVE_PATH),
            (top1, touches[0], PERPENDICULAR), (top1, touches[1], PERPENDICULAR),
            (top2, touches[2], PERPENDICULAR), (top2, touches[3], PERPENDICULAR),
            (top1, middle, PERPENDICULAR), (middle, top2, PERPENDICULAR)]
        self.parts = [(c, centre, inradius, 0.0),
                      (halves[0], centre1, inradius1, bottom),
                      (halves[1], centre2, inradius2, bottom)]
        self.height = bottom + max(inradius1, inradius2)
        self.critical = [bottom, bottom + inradius1, bottom + inradius2]

    def contours(self, level):
        """The molecule's section at a height between 0 and its height, as
        a list of rings, each a list of points.

        Sink-folding the molecule at that height folds along it.
        """
        parts = self.parts
        if self.split is not None:
            # Below the active path, the whole quadrangle shrinks; above it,
            # the two triangles.
            parts = parts[:1] if level <= parts[1][3] else parts[1:]
        rings = []
        for corners, centre, inradius, bottom in parts:
            if bottom <= level < bottom + inradius:
                shrunk = centre + (corners - centre) * (1 - (level - bottom) / inradius)
                rings.append([tuple(map(float, q)) for q in shrunk])
        return rings


def active_path(corners, radii, centre, inradius):
    """Where a quadrangle molecule's active path appears, as (s, i): it
    joins corners i and i + 2 when the quadrangle has shrunk by s times
    its incircle's radius. None if it only appears at the top.

    Shrunk by s, the quadrangle's diagonal from i to i + 2 is 1 - s times
    as long as before, and the shrunk disks' radii there add up to
    r_i + r_j - s (t_i + t_j), where t_i is the distance from corner i to
    where the incircle touches its edges.
    """
    e = np.roll(corners, -1, axis=0) - corners
    tangents = ((centre - corners) * e).sum(axis=1) / np.hypot(*e.T)
    best = None
    for i in (0, 1):
        j = i + 2
        diagonal = math.dist(corners[i], corners[j])
        below = diagonal - tangents[i] - tangents[j]
        if below > 0:
            s = (diagonal - radii[i] - radii[j]) / below
            if 0 < s < 1 - DEGENERATE and (best is None or s < best[0]):
                best = (float(s), i)
    return best
