"""
Save the drawing on a Tk canvas as a PDF, PNG or SVG file, to print.

The canvas items are drawn again in the file's format rather than captured
from the screen, so the PDF and the SVG are vector graphics, sharp at any
size, and the PNG has a few times the screen's resolution. All three have
the canvas's size at PIXELS_PER_INCH, so that they print the same size:
the PNG says its resolution for that.

This draws the kinds of items the app draws: lines, polygons and ovals, with
their colours, widths and numeric dash patterns. The canvas is the sheet of
paper, so the file shows all of it, on the canvas's background colour, with
a thin frame around it to show where the paper ends on the printed sheet.
"""

import io
import math
import os
import zlib
from typing import NamedTuple

from PIL import Image, ImageDraw

PIXELS_PER_INCH = 96  # the canvas pixels to an inch in the files
PNG_SIZE = 3000  # the PNG's longer side, in pixels
# The PNG is drawn this many times larger and then shrunk, which smooths the
# edges of its lines.
SUPERSAMPLING = 2
FRAME_COLOR = (136, 136, 136)


class Shape(NamedTuple):
    """Something to draw: a canvas item, or the background or the frame."""
    kind: str  # "line", "polygon" or "oval"
    # The line's or polygon's points, or the top left and the bottom right
    # corners of the oval's bounding box.
    points: list
    fill: tuple | None  # the colour inside, as (r, g, b) from 0 to 255
    stroke: tuple | None  # the colour of the line, or of the outline
    width: float  # the width of the line or the outline
    dash: tuple  # the lengths of the dashes and the gaps, () if solid


def save(canvas, path, skip_tags=()):
    """Save the canvas's drawing as a PDF, PNG or SVG file, by path's extension.

    The items with any of skip_tags are left out. Raises ValueError for
    other extensions, and OSError if the file can't be written.
    """
    writers = {".pdf": pdf, ".png": png, ".svg": svg}
    extension = os.path.splitext(path)[1].lower()
    if extension not in writers:
        raise ValueError(
            f"Can't save as {extension or 'a file without an extension'}: "
            "the file name should end in .pdf, .png or .svg."
        )
    data = writers[extension](canvas_shapes(canvas, skip_tags),
                              canvas.winfo_width(), canvas.winfo_height())
    with open(path, "wb") as f:
        f.write(data)


def canvas_shapes(canvas, skip_tags=()):
    """The shapes to draw the canvas: its background, its items and a frame.

    The items come from the bottom up, leaving out those with any of
    skip_tags.
    """
    def color(name):
        if not name:
            return None
        return tuple(c // 257 for c in canvas.winfo_rgb(name))

    width, height = canvas.winfo_width(), canvas.winfo_height()
    corners = [(0, 0), (width, 0), (width, height), (0, height)]
    shapes = [Shape("polygon", corners, color(canvas.cget("background")),
                    None, 0, ())]
    for item in canvas.find_all():
        if set(canvas.gettags(item)) & set(skip_tags):
            continue
        kind = canvas.type(item)
        if kind == "line":
            fill, stroke = None, canvas.itemcget(item, "fill")
        elif kind in ("polygon", "oval"):
            fill = canvas.itemcget(item, "fill")
            stroke = canvas.itemcget(item, "outline")
        else:
            raise ValueError(f"Can't save a canvas {kind}.")
        coords = canvas.coords(item)
        points = list(zip(coords[::2], coords[1::2]))
        if kind == "oval":
            (x1, y1), (x2, y2) = points
            points = [(min(x1, x2), min(y1, y2)), (max(x1, x2), max(y1, y2))]
        dash = canvas.tk.splitlist(canvas.itemcget(item, "dash"))
        shapes.append(Shape(kind, points, color(fill), color(stroke),
                            float(canvas.itemcget(item, "width")),
                            tuple(map(float, dash))))
    # The frame is inset by half its width, so that all of it is on the paper.
    inset = [(0.5, 0.5), (width - 0.5, 0.5), (width - 0.5, height - 0.5),
             (0.5, height - 0.5)]
    shapes.append(Shape("polygon", inset, None, FRAME_COLOR, 1, ()))
    return shapes


# --- PDF -------------------------------------------------------------------

def pdf(shapes, width, height):
    """A one-page PDF of shapes on a width x height canvas, as bytes."""
    scale = 72 / PIXELS_PER_INCH  # points per canvas pixel
    # Draw in canvas pixels, with y pointing down as on the canvas. Lines
    # have butt caps and round joins, as on the canvas.
    ops = [f"{num(scale)} 0 0 {num(-scale)} 0 {num(height * scale)} cm",
           "0 J 1 j"]
    for shape in shapes:
        if shape.fill is None and shape.stroke is None:
            continue
        ops.append("q")
        if shape.fill is not None:
            ops.append(f"{pdf_color(shape.fill)} rg")
        if shape.stroke is not None:
            ops += [f"{pdf_color(shape.stroke)} RG", f"{num(shape.width)} w",
                    f"[{' '.join(map(num, shape.dash))}] 0 d"]
        ops += pdf_path(shape)
        if shape.stroke is None:
            ops.append("f*")
        else:
            ops.append("S" if shape.fill is None else "B*")
        ops.append("Q")
    content = zlib.compress("\n".join(ops).encode())

    page = f"0 0 {num(width * scale)} {num(height * scale)}"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        f"<< /Type /Page /Parent 2 0 R /MediaBox [{page}] "
        "/Resources << >> /Contents 4 0 R >>".encode(),
        f"<< /Length {len(content)} /Filter /FlateDecode >>\nstream\n"
        .encode() + content + b"\nendstream",
    ]
    # The comment with bytes above 127 marks the file as binary.
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    out += (f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref}\n%%EOF\n").encode()
    return bytes(out)


def pdf_path(shape):
    """The PDF operators for the path of a shape."""
    if shape.kind == "oval":
        (x1, y1), (x2, y2) = shape.points
        cx, cy, rx, ry = (x1 + x2) / 2, (y1 + y2) / 2, (x2 - x1) / 2, (y2 - y1) / 2
        # A quarter of the oval at a time, as a Bezier curve whose control
        # points are k of a radius away from its ends, along the tangents.
        k = 4 / 3 * (math.sqrt(2) - 1)
        ends = [(1, 0), (0, 1), (-1, 0), (0, -1), (1, 0)]
        ops = [f"{num(cx + rx)} {num(cy)} m"]
        for (ax, ay), (bx, by) in zip(ends, ends[1:]):
            curve = [(ax + k * bx, ay + k * by), (bx + k * ax, by + k * ay),
                     (bx, by)]
            ops.append(" ".join(f"{num(cx + rx * u)} {num(cy + ry * v)}"
                                for u, v in curve) + " c")
        return ops + ["h"]
    (x, y), *rest = shape.points
    ops = [f"{num(x)} {num(y)} m"] + [f"{num(x)} {num(y)} l" for x, y in rest]
    return ops + ["h"] if shape.kind == "polygon" else ops


def pdf_color(rgb):
    return " ".join(num(c / 255) for c in rgb)


# --- SVG -------------------------------------------------------------------

def svg(shapes, width, height):
    """An SVG image of shapes on a width x height canvas, as bytes."""
    scale = 72 / PIXELS_PER_INCH  # points per canvas pixel
    elements = []
    for shape in shapes:
        attributes = {"fill": svg_color(shape.fill)}
        if shape.stroke is not None:
            attributes["stroke"] = svg_color(shape.stroke)
            attributes["stroke-width"] = num(shape.width)
            if shape.dash:
                attributes["stroke-dasharray"] = " ".join(map(num, shape.dash))
        if shape.kind == "oval":
            tag = "ellipse"
            (x1, y1), (x2, y2) = shape.points
            attributes.update(cx=num((x1 + x2) / 2), cy=num((y1 + y2) / 2),
                              rx=num((x2 - x1) / 2), ry=num((y2 - y1) / 2))
        else:
            tag = "polyline" if shape.kind == "line" else "polygon"
            attributes["points"] = " ".join(f"{num(x)},{num(y)}"
                                            for x, y in shape.points)
        elements.append(f"<{tag} " + " ".join(
            f'{name}="{value}"' for name, value in attributes.items()) + "/>")
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{num(width * scale)}pt" height="{num(height * scale)}pt" '
        f'viewBox="0 0 {num(width)} {num(height)}" '
        'fill-rule="evenodd" stroke-linejoin="round">\n'
        + "\n".join(elements) + "\n</svg>\n"
    ).encode()


def svg_color(rgb):
    return "none" if rgb is None else "#{:02x}{:02x}{:02x}".format(*rgb)


# --- PNG -------------------------------------------------------------------

def png(shapes, width, height):
    """A PNG image of shapes on a width x height canvas, as bytes."""
    scale = PNG_SIZE / max(width, height)  # PNG pixels per canvas pixel
    big = scale * SUPERSAMPLING
    image = Image.new("RGB", (round(width * scale) * SUPERSAMPLING,
                              round(height * scale) * SUPERSAMPLING), "white")
    draw = ImageDraw.Draw(image)
    for shape in shapes:
        points = [(x * big, y * big) for x, y in shape.points]
        line_width = max(1, round(shape.width * big))
        if shape.kind == "oval":
            draw.ellipse(points, fill=shape.fill, outline=shape.stroke,
                         width=line_width)
            continue
        if shape.fill is not None:
            draw.polygon(points, fill=shape.fill)
        if shape.stroke is not None:
            if shape.kind == "polygon":
                points.append(points[0])
            for dash in dashes(points, [d * big for d in shape.dash]):
                draw.line(dash, fill=shape.stroke, width=line_width,
                          joint="curve")
    image = image.reduce(SUPERSAMPLING)
    out = io.BytesIO()
    dpi = PIXELS_PER_INCH * scale
    image.save(out, "PNG", dpi=(dpi, dpi))
    return out.getvalue()


def dashes(points, pattern):
    """The dashes of the polyline through points, as polylines.

    pattern gives the lengths of the dashes and the gaps between them in
    turn, over and over; with an empty one, the whole line is one dash.
    """
    if sum(pattern) <= 0:
        return [points]
    if len(pattern) % 2:
        pattern = pattern * 2  # so that the dashes and the gaps alternate
    pieces = []
    piece = [points[0]]  # the dash so far, or None in a gap
    i, left = 0, pattern[0]  # the part of the pattern we're in, and its rest
    for a, b in zip(points, points[1:]):
        length = math.dist(a, b)
        done = 0  # how far from a the pattern has got
        while length - done > left:
            done += left
            p = (a[0] + (b[0] - a[0]) * done / length,
                 a[1] + (b[1] - a[1]) * done / length)
            if piece is None:
                piece = [p]
            else:
                pieces.append(piece + [p])
                piece = None
            i = (i + 1) % len(pattern)
            left = pattern[i]
        left -= length - done
        if piece is not None:
            piece.append(b)
    if piece is not None and len(piece) > 1:
        pieces.append(piece)
    return pieces


def num(x):
    """x for a PDF or an SVG file: to three decimal places, without the zeros."""
    return f"{x:.3f}".rstrip("0").rstrip(".")
