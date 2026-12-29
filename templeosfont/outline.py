"""
TempleOS Font Generator | Created by Umiko Systems (https://github.com/umikosystems)

Turn pixel bitmaps into font outlines.

A glyph is a grid of on/off pixels. The outline is the union of the on
pixels' squares, traced into closed contours so the font has no overlapping
shapes. Contours go clockwise around filled areas and counterclockwise around
holes, which is what TrueType expects. CFF (OTF) wants the opposite, so the
OTF builder reverses them.

The styled variant can also round every corner with a quadratic curve whose
control point is the original corner, which keeps the pixel look but makes
it softer.
"""

from dataclasses import dataclass

# Directions on the lattice, y pointing up
RIGHT, UP, LEFT, DOWN = (1, 0), (0, 1), (-1, 0), (0, -1)


def _turn_right(d):
    return (d[1], -d[0])


def _turn_left(d):
    return (-d[1], d[0])


def trace(bitmap, join_diagonals=True):
    """Trace a bitmap (rows top first) into lattice polygons.

    Returns a list of contours, each a list of (x, y) lattice corners with
    y pointing up and y=0 at the bottom of the grid. Collinear points are
    removed, so every point is a real corner.

    Where two pixels touch only at a corner, join_diagonals=True turns
    into the neighbor so both end up in one contour. That is what the exact
    font uses: FreeType 2.14 (the version in current Pillow) moved a whole
    row of pixels when two separate contours met at a single corner, for
    example the accent and body of â. The rounded style passes False, which
    keeps the two pixels as separate shapes so their rounded corners pull
    apart cleanly.
    """
    first, last = (_turn_left, _turn_right) if join_diagonals else (_turn_right, _turn_left)
    h = len(bitmap)
    edges = {}  # Start point -> list of directions still unused

    def add(p, d):
        q = (p[0] + d[0], p[1] + d[1])
        back = (-d[0], -d[1])
        if back in edges.get(q, []):
            edges[q].remove(back)  # Shared edge between two pixels cancels
        else:
            edges.setdefault(p, []).append(d)

    for r, row in enumerate(bitmap):
        for c, on in enumerate(row):
            if not on:
                continue
            y = h - 1 - r
            # Clockwise square: up, right, down, left
            add((c, y), UP)
            add((c, y + 1), RIGHT)
            add((c + 1, y + 1), DOWN)
            add((c + 1, y), LEFT)

    contours = []
    while True:
        start = next((p for p, ds in sorted(edges.items()) if ds), None)
        if start is None:
            break
        d = edges[start].pop(0)
        pts = [start]
        p = (start[0] + d[0], start[1] + d[1])
        # Every corner has as many edges in as out, so walking always gets
        # back to the start and the walk is one closed loop.
        while p != start:
            outs = edges.get(p, [])
            for cand in (first(d), d, last(d)):
                if cand in outs:
                    outs.remove(cand)
                    d = cand
                    break
            else:
                raise RuntimeError("open contour while tracing")
            pts.append(p)
            p = (p[0] + d[0], p[1] + d[1])
        contours.append(_simplify(pts))
    return contours


def _simplify(pts):
    """Drop points that sit in the middle of a straight run."""
    out = []
    n = len(pts)
    for i in range(n):
        a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
        if (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]) != 0:
            out.append(b)
    return out


@dataclass
class OutlineStyle:
    unit: int  # Font units per lattice step
    y_offset: int  # Font units added to every y (negative = below baseline)
    x_offset: int = 0
    convex_radius: int = 0  # Rounding of outward corners, in font units
    concave_radius: int = 0  # Rounding of inward corners, in font units


def draw(pen, contours, style):
    """Draw traced contours with a fontTools pen, rounding corners if asked."""
    u, ox, oy = style.unit, style.x_offset, style.y_offset

    def pt(p):
        return (p[0] * u + ox, p[1] * u + oy)

    for poly in contours:
        pts = [pt(p) for p in poly]
        n = len(pts)
        if not style.convex_radius and not style.concave_radius:
            pen.moveTo(pts[0])
            for p in pts[1:]:
                pen.lineTo(p)
            pen.closePath()
            continue
        segs = []
        for i in range(n):
            a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
            cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
            # Clockwise contours: a right turn (negative cross) is convex
            r = style.convex_radius if cross < 0 else style.concave_radius
            len_in = abs(b[0] - a[0]) + abs(b[1] - a[1])
            len_out = abs(c[0] - b[0]) + abs(c[1] - b[1])
            r = min(r, len_in // 2, len_out // 2)
            if r <= 0:
                segs.append((b, b, b))
                continue
            enter = (b[0] + _sign(a[0] - b[0]) * r, b[1] + _sign(a[1] - b[1]) * r)
            leave = (b[0] + _sign(c[0] - b[0]) * r, b[1] + _sign(c[1] - b[1]) * r)
            segs.append((enter, b, leave))
        pen.moveTo(segs[0][2])
        for i in range(1, n + 1):
            enter, corner, leave = segs[i % n]
            if enter == corner:
                pen.lineTo(corner)
            else:
                pen.lineTo(enter)
                pen.qCurveTo(corner, leave)
        pen.closePath()


def _sign(v):
    return (v > 0) - (v < 0)


def scale2x(bitmap):
    """EPX / Scale2x pixel-art upscale: doubles the grid and softens diagonals."""
    h, w = len(bitmap), len(bitmap[0])

    def px(r, c):
        return bitmap[r][c] if 0 <= r < h and 0 <= c < w else False

    out = [[False] * (w * 2) for _ in range(h * 2)]
    for r in range(h):
        for c in range(w):
            p = bitmap[r][c]
            a, b, cl, d = px(r - 1, c), px(r, c + 1), px(r, c - 1), px(r + 1, c)
            e0 = a if (cl == a and cl != d and a != b) else p
            e1 = b if (a == b and a != cl and b != d) else p
            e2 = cl if (d == cl and d != b and cl != a) else p
            e3 = d if (b == d and b != a and d != cl) else p
            out[2 * r][2 * c], out[2 * r][2 * c + 1] = e0, e1
            out[2 * r + 1][2 * c], out[2 * r + 1][2 * c + 1] = e2, e3
    return out
