"""
Save the polygons to a file, with the grid they were drawn on, and open them
again, to draw on later or to use in scripts.

The file is JSON: an object with the name of the grid, as the app's Grid box
names it, and the polygons, each a list of its [x, y] points, in the plane's
coordinates, the ones the app works in (at 100%, a canvas pixel each, with
the paper's top left corner at (0, 0) and y pointing down). For example, a
square and a triangle on the square grid:

    {
      "format": "pyrigami polygons",
      "version": 1,
      "grid": "square",
      "polygons": [
        [[300, 200], [500, 200], [500, 400], [300, 400]],
        [[600, 200], [700, 200], [650, 280]]
      ]
    }

The grid may be left out, and then the app keeps the grid it has.

The numbers are written so that they read back exactly, which keeps
triangle grid points in line exactly in line (see app.TRIANGLE_ROW_HEIGHT).
Opening a file only checks that it has polygons of points, and that the
grid, if any, is a name; whether the app has that grid, and whether the
polygons make a shape that can be folded, is up to the app, as for polygons
drawn by hand.
"""

import json
import math
from typing import NamedTuple

FORMAT = "pyrigami polygons"
VERSION = 1
EXTENSION = ".json"


class PolygonFile(NamedTuple):
    """What a polygon file holds."""
    polygons: list  # the polygons, as lists of (x, y) points
    grid: str | None  # the name of the grid, or None if it's left out


def save(path, polygons, grid=None):
    """Save the polygons to a file, with the name of the grid unless it's
    None. Raises OSError if the file can't be written."""
    with open(path, "w", encoding="utf-8") as f:
        f.write(dumps(polygons, grid))


def load(path):
    """What a polygon file holds, as a PolygonFile.

    Raises OSError if the file can't be read, and ValueError if it isn't
    a polygon file.
    """
    with open(path, encoding="utf-8") as f:
        try:
            text = f.read()
        except UnicodeDecodeError:
            raise ValueError("This isn't a polygon file: it isn't text.")
    return loads(text)


def dumps(polygons, grid=None):
    """The polygons, and the name of the grid unless it's None, as the text
    of a polygon file, a polygon to a line."""
    lines = [json.dumps([list(point) for point in poly]) for poly in polygons]
    return (
        "{\n"
        f'  "format": {json.dumps(FORMAT)},\n'
        f'  "version": {VERSION},\n'
        + ("" if grid is None else f'  "grid": {json.dumps(grid)},\n')
        + '  "polygons": ['
        + ",".join(f"\n    {line}" for line in lines)
        + ("\n  ]\n" if lines else "]\n")
        + "}\n"
    )


def loads(text):
    """What the text of a polygon file holds; see load()."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"This isn't a polygon file: it isn't JSON ({e}).")
    if not isinstance(data, dict) or "polygons" not in data:
        raise ValueError('This isn\'t a polygon file: it has no "polygons".')
    if data.get("format", FORMAT) != FORMAT:
        raise ValueError(f"This isn't a polygon file: it's a "
                         f"{data['format']!r} file.")
    version = data.get("version", VERSION)
    if not isinstance(version, int) or version > VERSION:
        raise ValueError(f"This polygon file is version {version}, newer "
                         f"than this app's {VERSION}.")
    if not isinstance(data["polygons"], list):
        raise ValueError('The "polygons" should be a list of polygons.')
    grid = data.get("grid")
    if grid is not None and not isinstance(grid, str):
        raise ValueError(f'The "grid" should be the name of a grid, not '
                         f"{json.dumps(grid)}.")
    return PolygonFile(
        [polygon(poly, i) for i, poly in enumerate(data["polygons"], 1)],
        grid)


def polygon(points, number):
    """Polygon #number of a file, from the list of its points there.

    A last point repeating the first is dropped, as the polygon closes
    anyway.
    """
    if not isinstance(points, list):
        raise ValueError(f"Polygon #{number} should be a list of points.")
    points = [point(p, number) for p in points]
    if len(points) > 1 and points[-1] == points[0]:
        points.pop()
    if len(points) < 3:
        raise ValueError(f"Polygon #{number} has fewer than three points.")
    return points


def point(p, number):
    """A point of polygon #number, from its [x, y] in a file."""
    if (not isinstance(p, list) or len(p) != 2
            or not all(isinstance(c, (int, float)) and not isinstance(c, bool)
                       and math.isfinite(c) for c in p)):
        raise ValueError(f"Polygon #{number} has a point that isn't two "
                         f"numbers: {json.dumps(p)}.")
    return (p[0], p[1])
