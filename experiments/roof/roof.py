"""
The roof over the straight skeleton of the polygons, as a 3D model.

This is the roof-raising view of the straight skeleton (Aichholzer, Aurenhammer,
Alberts and Gärtner): every edge of the polygons raises a roof face over the
inside at a 45° slope, so a point's height is the time the edge's wavefront
takes to reach it. The faces are the straight skeleton's faces, so the roof's
ridges and valleys lie right above the skeleton arcs. A horizontal cut through
the roof at height t is the wavefront at time t, shrunk in by t from every edge.

Writes the roof, closed off underneath by the polygons, as an OBJ file. Its
units are canvas pixels, centred on the polygons, with y pointing up, so that
the model isn't mirrored when seen from above. Then it checks that the faces
meeting at each skeleton node give it the same height, and that the roof
matches CGAL's own roof (compas_cgal's extrude).

Edges on the same line raise their faces in the same plane, as on the triangle
grid's turtle, so the skeleton arc between two such faces is no ridge or
valley but a line across a flat part of the roof. The app folds it as a valley
(see skeleton_folds()); here it counts as flat.

With --json, it also writes the faces, their triangles and the ridges and
valleys, for viewing the roof in a browser.

Run from the repository root with:
    python experiments/roof/roof.py assets/turtle.json assets/turtle_roof.obj
"""

import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np
from compas_cgal.straight_skeleton_2 import extrude
from shapely import Polygon, constrained_delaunay_triangles

from src.fold_and_cut import left_normal, skeleton_faces, skeleton_folds
from src.geometry import group_holes, signed_area, skeleton_arcs
from src.polygon_file import load

TOL = 1e-6


def roof(polygons):
    """The roof over the inside of the polygons.

    Returns (faces, folds, bases). faces is a list of (points, edge), one per
    skeleton face: points go around the face with their heights as (x, y, z),
    and edge is its cut edge. folds maps each skeleton arc to "M" for a ridge,
    "V" for a valley or "F" for flat. bases lists each region's (outer, holes).
    """
    faces, folds, bases = [], {}, []
    for i, hole_ids in group_holes(polygons):
        outer, holes = polygons[i], [polygons[j] for j in hole_ids]
        arcs = skeleton_arcs(outer, holes)
        contours = [outer] + holes
        sides = {}  # arc -> the cut edges of the faces on its two sides
        for ring, edge in skeleton_faces(arcs, contours):
            faces.append(([(x, y, height((x, y), edge)) for x, y in ring], edge))
            for a, b in zip(ring, ring[1:] + ring[:1]):
                sides.setdefault(frozenset((a, b)), []).append(edge)
        # Inside the polygons, the app's mountain folds are the roof's ridges.
        for arc, fold in skeleton_folds([(arcs, contours, True)]).items():
            edges = sides[arc]
            folds[arc] = ("F" if len(edges) == 2 and same_plane(*edges)
                          else fold)
        bases.append((outer, holes))
    return faces, folds, bases


def same_plane(edge1, edge2):
    """Whether the roof faces over the two edges lie in the same plane.

    They do if the edges lie on the same line with the inside on the same
    side, as the roof rises from the line towards the inside.
    """
    n1, n2 = left_normal(*edge1), left_normal(*edge2)
    return (np.allclose(n1, n2, atol=1e-9)
            and abs(np.dot(n1, np.subtract(edge2[0], edge1[0]))) < TOL)


def height(point, edge):
    """How far the point is from the edge's line, on the edge's left side."""
    a, b = edge
    h = float(np.dot(np.subtract(point, a), left_normal(a, b)))
    assert h > -TOL, (point, edge, h)
    return max(h, 0.0)


def check_heights(faces):
    """Check that every face meeting at a point gives it the same height."""
    heights = {}
    for points, _ in faces:
        for x, y, z in points:
            heights.setdefault((x, y), []).append(z)
    worst = max(max(zs) - min(zs) for zs in heights.values())
    assert worst < TOL, f"faces disagree on a height by {worst}"
    return heights


def triangles(points):
    """Triangulate a face, or a region with holes, in the plane.

    points is a list of (x, y, ...) points, or an (outer, holes) pair. Returns
    the triangles as (x, y) points, each going around the same way as the
    outer ring.
    """
    outer, holes = points if isinstance(points, tuple) else (points, [])
    shape = Polygon([p[:2] for p in outer], [[p[:2] for p in h] for h in holes])
    sign = signed_area([p[:2] for p in outer]) > 0
    result = []
    for tri in constrained_delaunay_triangles(shape).geoms:
        ring = list(tri.exterior.coords)[:3]
        result.append(ring if (signed_area(ring) > 0) == sign else ring[::-1])
    return result


def mesh(faces, bases):
    """The closed roof mesh, as (vertices, faces) with faces as index lists.

    Roof faces stay whole; the floor underneath is triangulated, since it may
    have holes. Every face goes counter-clockwise seen from outside.
    """
    heights = check_heights(faces)
    index, vertices = {}, []

    def vertex(x, y, z):
        key = (x, y, z)
        if key not in index:
            index[key] = len(vertices)
            vertices.append(key)
        return index[key]

    def lift(x, y):
        return vertex(x, y, max(heights.get((x, y), [0.0])))

    polys = []
    # skeleton_faces' rings have positive signed area in (x, y), which is
    # counter-clockwise seen from +z: outward for a roof face.
    for points, _ in faces:
        polys.append([lift(x, y) for x, y, _ in points])
    for outer, holes in bases:
        for tri in triangles((outer, holes)):
            if signed_area(tri) > 0:
                tri = tri[::-1]  # the floor faces down
            polys.append([vertex(x, y, 0.0) for x, y in tri])
    return vertices, polys


def volume(vertices, polys):
    """The volume of a closed mesh whose faces go counter-clockwise outside."""
    total = 0.0
    for poly in polys:
        p0 = np.array(vertices[poly[0]])
        for i in range(1, len(poly) - 1):
            p1, p2 = np.array(vertices[poly[i]]), np.array(vertices[poly[i + 1]])
            total += np.dot(p0, np.cross(p1, p2)) / 6
    return total


def corners(faces, vertices):
    """The mesh's corners: its points where at least three planes meet.

    That leaves out the skeleton nodes where two of the faces meeting there
    lie in the same plane, since such a node is just a point on a straight
    line of the roof. The floor's points are all kept.
    """
    edges = {}  # (x, y) -> the cut edges of the faces meeting there
    for points, edge in faces:
        for x, y, _ in points:
            edges.setdefault((x, y), []).append(edge)
    result = []
    for x, y, z in vertices:
        planes = []
        for edge in edges[(x, y)]:
            if not any(same_plane(edge, other) for other in planes):
                planes.append(edge)
        if z == 0.0 or len(planes) >= 3:
            result.append((x, y, z))
    return result


def check_against_cgal(bases, our_corners, our_volume):
    """Check the roof against CGAL's: the same corners and the same volume."""
    theirs = []
    cgal_volume = 0.0
    for outer, holes in bases:
        cgal_mesh, _ = extrude([(x, y, 0.0) for x, y in outer],
                               [[(x, y, 0.0) for x, y in h] for h in holes])
        vs, fs = cgal_mesh.to_vertices_and_faces()
        # CGAL can give a point twice, a rounding error apart.
        theirs += [v for i, v in enumerate(vs)
                   if all(math.dist(v, w) > TOL for w in vs[:i])]
        cgal_volume += abs(volume(vs, fs))
    assert len(theirs) == len(our_corners), (len(theirs), len(our_corners))
    for c in theirs:
        nearest = min(math.dist(c, v) for v in our_corners)
        assert nearest < TOL, (c, nearest)
    assert math.isclose(cgal_volume, our_volume, rel_tol=1e-9), \
        (cgal_volume, our_volume)
    return len(theirs), cgal_volume


def centre(polygons):
    xs = [x for poly in polygons for x, _ in poly]
    ys = [y for poly in polygons for _, y in poly]
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


def write_obj(path, vertices, polys, polygons, name):
    """Write the mesh as OBJ: y up, and the canvas's downward y as +z.

    Seen from above (from +y) with x to the right, +z points down the screen,
    as the canvas's y does, so the shape isn't mirrored.
    """
    cx, cy = centre(polygons)
    with open(path, "w") as f:
        f.write(f"# Straight skeleton roof of {name}, written by "
                "experiments/roof/roof.py\n")
        f.write("# Units: canvas pixels, centred on the polygons. y is up.\n")
        f.write(f"o {Path(path).stem}\n")
        for x, y, z in vertices:
            f.write(f"v {x - cx:.9g} {z:.9g} {y - cy:.9g}\n")
        # Swapping y and z mirrors the mesh, so reverse every face to keep
        # them counter-clockwise seen from outside.
        for poly in polys:
            f.write("f " + " ".join(str(i + 1) for i in reversed(poly)) + "\n")


def write_json(path, faces, folds, bases, polygons):
    """Write what a 3D viewer needs, centred, in canvas pixels with y down."""
    cx, cy = centre(polygons)

    def pt(p):
        return [round(p[0] - cx, 6), round(p[1] - cy, 6)] + \
            ([round(p[2], 6)] if len(p) > 2 else [])

    heights = {(x, y): z for points, _ in faces for x, y, z in points}
    data = {
        "faces": [{
            "points": [pt(p) for p in points],
            "edge": [pt(p) for p in edge],
            "triangles": [[pt((x, y, heights[(x, y)])) for x, y in tri]
                          for tri in triangles(points)],
        } for points, edge in faces],
        "arcs": [{
            "points": [pt((x, y, heights[(x, y)])) for x, y in arc],
            "fold": fold,
        } for arc, fold in ((tuple(a), f) for a, f in folds.items())],
        "polygons": [[pt(p) for p in poly] for poly in polygons],
        "floor": [[pt(p) for p in tri]
                  for base in bases for tri in triangles(base)],
        "apex": max(z for points, _ in faces for _, _, z in points),
    }
    with open(path, "w") as f:
        json.dump(data, f)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("polygons", help="a pyrigami polygons file")
    parser.add_argument("obj", help="where to write the OBJ model")
    parser.add_argument("--json", help="also write the roof as JSON here")
    args = parser.parse_args()

    polygons = load(args.polygons).polygons
    faces, folds, bases = roof(polygons)
    vertices, polys = mesh(faces, bases)
    our_volume = volume(vertices, polys)
    assert our_volume > 0, "the faces should go counter-clockwise outside"
    n_corners, cgal_volume = check_against_cgal(
        bases, corners(faces, vertices), our_volume)

    count = {f: sum(v == f for v in folds.values()) for f in "MVF"}
    print(f"{len(polygons)} polygon(s), {len(faces)} roof faces, "
          f"{count['M']} ridges, {count['V']} valleys, {count['F']} flat arcs")
    print(f"apex height {max(z for _, _, z in vertices):.6g} px")
    print(f"heights agree where faces meet; all {n_corners} corners match "
          "CGAL's")
    print(f"volume {our_volume:.9g} px^3, CGAL's {cgal_volume:.9g} px^3")

    write_obj(args.obj, vertices, polys, polygons, Path(args.polygons).name)
    print(f"wrote {args.obj}")
    if args.json:
        write_json(args.json, faces, folds, bases, polygons)
        print(f"wrote {args.json}")


if __name__ == "__main__":
    main()
