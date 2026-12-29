"""
TempleOS Font Generator | Created by Umiko Systems (https://github.com/umikosystems)

Lift the sword out of the original TempleOS logo, pixel for pixel.

The logo (source/TempleOS-logo.png, 350x290, only TempleOS palette colors)
has a long sword lying diagonally behind the word "TempleOS" and the
scales. Its pixels are kept exactly as they are: the white and light gray
dithered blade, the gold (yellow and brown) crossguard and the faded gray
grip.

Two parts of the blade are hidden in the logo, behind the scales' beam and
behind the letters. The blade is the same all the way along, so each hidden
pixel is filled with the logo's own blade pixel a few steps further along
the blade, using a step of (-3, +4) pixels. That step runs along the blade
almost exactly (it drifts sideways by 0.04 px), so edges and dither carry
on unchanged across the gap.
"""

import numpy as np
from PIL import Image

STEP = (-3, 4)  # Along the blade, toward the hilt
BAND = 10.6  # Half width of the blade around its axis, in logo pixels
GUARD_T = (95.0, 170.0)  # Where the crossguard sits along the axis
GUARD_HALF_WIDTH = 42.0


def _names(img, colors):
    lut = {rgb: name for name, rgb in colors.items()}
    arr = np.array(img.convert("RGB"))
    h, w, _ = arr.shape
    out = [[lut.get(tuple(int(v) for v in arr[y, x])) for x in range(w)] for y in range(h)]
    return out, w, h


def extract(path, colors, with_origin=False):
    """Return the sword as a sprite grid (rows of color names or None).

    With with_origin=True, also return the (x, y) in the logo of the grid's
    top-left corner, and the number of hidden pixels that were filled in.
    """
    grid, w, h = _names(Image.open(path), colors)

    # Blade axis from its white and light gray pixels, leaving out the birds
    pts = [(x, y) for y in range(h) for x in range(w)
           if grid[y][x] in ("WHITE", "LTGRAY") and not (y < 108 and x < 170)]
    p = np.array(pts, dtype=float)
    c = p.mean(axis=0)
    d = np.linalg.svd(p - c)[2][0]
    if d[1] < 0:
        d = -d  # Point toward the hilt (down and left)
    n = np.array([-d[1], d[0]])

    def coords(x, y):
        v = np.array([x, y], dtype=float) - c
        return float(v @ d), float(v @ n)

    out = [[None] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            t, o = coords(x, y)
            col = grid[y][x]
            in_guard = GUARD_T[0] <= t <= GUARD_T[1] and abs(o) <= GUARD_HALF_WIDTH
            if in_guard and col in ("YELLOW", "BROWN", "WHITE", "LTGRAY"):
                out[y][x] = col
                continue
            if abs(o) > BAND:
                continue
            if col in ("WHITE", "LTGRAY"):
                out[y][x] = col
            elif col != "LTCYAN" and not in_guard:
                out[y][x] = _fill(grid, x, y, w, h)  # Hidden behind beam or text
    cropped, origin = _crop(out)
    if with_origin:
        return cropped, origin
    return cropped


def count_filled(path, colors):
    """How many sword pixels were hidden in the logo and filled in."""
    grid, w, h = _names(Image.open(path), colors)
    sword, origin = extract(path, colors, with_origin=True)
    n = 0
    for y, row in enumerate(sword):
        for x, col in enumerate(row):
            if col is not None and grid[y + origin[1]][x + origin[0]] != col:
                n += 1
    return n


def _fill(grid, x, y, w, h):
    """Blade pixel to use for a hidden spot: the nearest visible one along the blade."""
    for k in range(1, 60):
        for sign in (1, -1):
            xx, yy = x + sign * k * STEP[0], y + sign * k * STEP[1]
            if 0 <= xx < w and 0 <= yy < h:
                col = grid[yy][xx]
                if col in ("WHITE", "LTGRAY"):
                    return col
                if col == "LTCYAN":
                    return None
    return None


def _crop(out):
    rows = [i for i, r in enumerate(out) if any(r)]
    cols = [j for j in range(len(out[0])) if any(r[j] for r in out)]
    return [r[cols[0]:cols[-1] + 1] for r in out[rows[0]:rows[-1] + 1]], (cols[0], rows[0])
