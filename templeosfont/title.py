"""
TempleOS Font Generator | Created by Umiko Systems (https://github.com/umikosystems)

templeosfont/title.py
The title art

Title art in the colors of the original TempleOS logo: big lettering in the TempleOS
Halo font with the logo's own sword behind it and a halo above.

The letters are yellow with a black outline and a dark gray shadow down and to the
right, like "TempleOS" in the logo, on a light cyan background. A white sticker outline
and small tilts add the anime touch.

Every color is one of TempleOS's 16. The soft glows behind the halo and sword and the
corner light are the only non-palette touches.

The halo and the sword are sprites: lists of rows of color names, or None for
see-through, drawn on a small grid and scaled up with hard pixel edges, the way TempleOS
draws its own sprites.

The sword is lifted out of the logo (source/TempleOS-logo.png, 350x290, only TempleOS
palette colors) pixel for pixel: the white and light gray dithered blade, the gold
(yellow and brown) crossguard and the faded gray grip. Two parts of the blade are hidden
in the logo, behind the scales' beam and behind the letters. The blade is the same all
the way along, so each hidden pixel is filled with the logo's own blade pixel a few
steps further along the blade, using a step of (-3, +4) pixels. That step runs along
the blade almost exactly (it drifts sideways by 0.04 px), so edges and dither carry on
unchanged across the gap.
"""

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

SWORD_STEP = (-3, 4)  # Along the blade, toward the hilt
SWORD_BAND = 10.6  # Half width of the blade around its axis, in logo pixels
GUARD_T = (95.0, 170.0)  # Where the crossguard sits along the axis
GUARD_HALF_WIDTH = 42.0
LOGO_WORD_CENTER = (171, 125)  # Middle of "TempleOS" in the logo


@dataclass
class TitleSpec:
    text: str = "TempleOS"
    width: int = 2560
    height: int = 1440
    transparent: bool = False  # No background or border, only the title, sword and halo
    sword: bool = True
    halo: bool = True
    logo_path: str = ""  # TempleOS logo PNG, for the sword


def render(spec, font_path, colors, unit=None):
    W, H = spec.width, spec.height

    if unit is None:
        # Font pixel size in output pixels, fitting the title into about 70% of the width
        probe = ImageFont.truetype(str(font_path), 800)
        text_w_em = probe.getlength(spec.text) / 800  # In ems (1 em = 8 font pixels)
        unit = max(4, int(W * 0.70 / (text_w_em * 8)))
        unit = min(unit, int(H * 0.28 / 8))

    font = ImageFont.truetype(str(font_path), unit * 8)
    word = _word(spec, font, unit, colors)

    # Vertical layout with the halo above the word
    sp = max(1, round(unit * 0.55))  # Sprite pixel size
    halo_h = 16 * sp if spec.halo else 0
    block_h = halo_h + word.height

    if block_h > H * 0.86 and unit > 4:
        # Too tall (short titles get big letters), so shrink and lay out again
        smaller = max(4, min(unit - 1, int(unit * H * 0.84 / block_h)))

        return render(spec, font_path, colors, unit=smaller)

    word_x = (W - word.width) // 2
    word_y = (H - block_h) // 2 + halo_h
    cx = W // 2
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    if not spec.transparent:
        _background(canvas, colors, unit)

    if spec.sword:
        # Move the word to where the whole sword fits on the canvas behind it
        grid, origin = _logo_sword(spec.logo_path, tuple(colors.items()))
        scale = max(
            1, int(H * 0.98 / len(grid))
        )  # Largest whole number that fits the height
        lx, ly = LOGO_WORD_CENTER[0] - origin[0], LOGO_WORD_CENTER[1] - origin[1]
        lo, hi = ly * scale, H - (len(grid) - ly) * scale
        cy = min(max(word_y + word.height // 2, lo), hi) if lo <= hi else (lo + hi) // 2
        word_y = cy - word.height // 2

        # The blade crosses the middle of the word the way it crosses "TempleOS" in the logo
        img = _sprite(grid, scale, colors)
        pos = (
            int(word_x + word.width / 2 - lx * scale),
            int(word_y + word.height / 2 - ly * scale),
        )

        _glow(canvas, img, pos, colors["WHITE"], radius=unit * 1.0, strength=0.6)
        canvas.alpha_composite(img, pos)

    if spec.halo:
        # Halo floating with its lower edge just above the word
        img = _sprite(_halo(), max(1, round(sp * 0.8)), colors)
        pos = (cx - img.width // 2, word_y - 2 * sp - img.height)

        _glow(canvas, img, pos, colors["YELLOW"], radius=unit * 1.6, strength=0.9)
        canvas.alpha_composite(img, pos)

    canvas.alpha_composite(word, (word_x, word_y))

    if not spec.transparent:
        # Double blue border, the way TempleOS draws window edges
        t = max(2, unit // 6)
        d = ImageDraw.Draw(canvas)

        for m in (t * 3, t * 5):
            d.rectangle(
                (m, m, W - 1 - m, H - 1 - m), outline=colors["BLUE"] + (255,), width=t
            )

    return canvas


def _paste_color(canvas, mask, color, offset=(0, 0)):
    layer = Image.new("RGBA", mask.size, color + (255,))
    layer.putalpha(mask)
    canvas.alpha_composite(layer, offset)


def _shift(mask, dx, dy):
    out = Image.new("L", mask.size, 0)
    out.paste(mask, (dx, dy))

    return out


def _fill_holes(mask):
    """
    Make every pixel the outside can't reach solid, keeping soft outer edges.

    The flood starts at a corner and spreads through everything that is not fully
    opaque, so the soft edge pixels outside keep their values and any gap or faint spot
    enclosed by the sticker becomes solid.
    """

    walls = mask.point(lambda v: 255 if v >= 250 else 0)
    ImageDraw.floodfill(walls, (0, 0), 128)
    enclosed = walls.point(lambda v: 0 if v == 128 else 255)

    return ImageChops.lighter(mask, enclosed)


def _bounce_pattern(n):
    """
    Small up and down offsets and tilts per letter, like hand-placed stickers
    """

    ys = [0.0, -0.45, 0.25, -0.2, 0.4, -0.35, 0.15, -0.5, 0.3, -0.1]
    rot = [-4.0, 3.0, -2.0, 5.0, -3.5, 2.5, -5.0, 3.5, -1.5, 4.0]

    return [(ys[i % len(ys)], rot[i % len(rot)]) for i in range(n)]


def _word(spec, font, unit, colors):
    """
    Render the title word with all its outline and shadow layers
    """

    inner = max(2, round(unit * 0.28))
    sticker = max(2, round(unit * 0.85))
    lshadow = max(2, round(unit * 0.32))
    sdrop = round(unit * 0.75)
    stroke = inner + lshadow + sticker  # Room for every layer
    pad = stroke * 2 + unit * 2
    advances = [font.getlength(ch) for ch in spec.text]
    tighten = unit * 0.15 - inner
    ascent, descent = font.getmetrics()
    word_w = int(sum(advances) - tighten * max(0, len(spec.text) - 1)) + 2 * pad
    word_h = ascent + descent + 2 * pad + sdrop
    masks = {
        k: Image.new("L", (word_w, word_h), 0) for k in ("fill", "inner", "sticker")
    }
    bounce = _bounce_pattern(len(spec.text))
    x = pad

    for ch, adv, (dy, rot) in zip(spec.text, advances, bounce):
        if ch.strip():
            lw, lh = int(adv + 2 * pad), ascent + descent + 2 * pad

            for key, width in (("fill", 0), ("inner", inner), ("sticker", stroke)):
                m = Image.new("L", (lw, lh), 0)
                ImageDraw.Draw(m).text(
                    (pad, pad),
                    ch,
                    font=font,
                    fill=255,
                    stroke_width=width,
                    stroke_fill=255,
                )

                if rot:
                    m = m.rotate(rot, resample=Image.BICUBIC, center=(lw / 2, lh / 2))

                ox, oy = int(x - pad), int(dy * unit)
                region = masks[key].crop((ox, oy, ox + lw, oy + lh))
                masks[key].paste(ImageChops.lighter(region, m), (ox, oy))

        x += adv - tighten

    # Close tiny gaps and fill counters so the sticker reads as one piece
    masks["sticker"] = _fill_holes(masks["sticker"].filter(ImageFilter.MaxFilter(3)))

    # White sticker with a blue shadow, then the logo's dark gray letter shadow (the
    # outlined letters moved down and right), the black outline and the yellow fill
    word = Image.new("RGBA", (word_w, word_h), (0, 0, 0, 0))
    _paste_color(word, _shift(masks["sticker"], 0, sdrop), colors["BLUE"])
    _paste_color(word, masks["sticker"], colors["WHITE"])
    _paste_color(word, _shift(masks["inner"], lshadow, lshadow), colors["DKGRAY"])
    _paste_color(word, masks["inner"], colors["BLACK"])
    _paste_color(word, masks["fill"], colors["YELLOW"])

    return word.crop(word.getbbox())


def _glow(canvas, sprite, pos, color, radius, strength):
    pad = int(radius * 3)
    big = Image.new("L", (sprite.width + 2 * pad, sprite.height + 2 * pad), 0)
    big.paste(sprite.split()[3], (pad, pad))
    big = big.filter(ImageFilter.GaussianBlur(radius))
    big = big.point(lambda v: min(255, int(v * strength)))
    _paste_color(canvas, big, color, (pos[0] - pad, pos[1] - pad))


def _background(canvas, colors, unit):
    W, H = canvas.size
    canvas.paste(colors["LTCYAN"] + (255,), (0, 0, W, H))

    # Soft white light in two corners
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    for (gx, gy), r in (
        ((W * 0.85, H * 0.05), W * 0.28),
        ((W * 0.12, H * 0.95), W * 0.24),
    ):
        m = Image.new("L", (W, H), 0)
        ImageDraw.Draw(m).ellipse((gx - r, gy - r, gx + r, gy + r), fill=60)
        _paste_color(
            glow, m.filter(ImageFilter.GaussianBlur(r * 0.45)), colors["WHITE"]
        )

    canvas.alpha_composite(glow)

    # Thin white rings
    d = ImageDraw.Draw(canvas)
    lw = max(1, unit // 10)

    for cxr, cyr, r in (
        (W * 0.5, H * 0.52, H * 0.62),
        (W * 0.5, H * 0.52, H * 0.86),
        (W * 0.06, H * 0.32, H * 0.06),
        (W * 0.93, H * 0.8, H * 0.05),
    ):
        d.ellipse(
            (cxr - r, cyr - r, cxr + r, cyr + r),
            outline=colors["WHITE"] + (90,),
            width=lw,
        )

    # Faint blue grid of TempleOS character cells at the title's scale
    grid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    gc = colors["BLUE"] + (16,)

    for gx in range(0, W, unit * 8):
        gd.line((gx, 0, gx, H), fill=gc, width=1)

    for gy in range(0, H, unit * 8):
        gd.line((0, gy, W, gy), fill=gc, width=1)

    canvas.alpha_composite(grid)


def _sprite(grid, scale, colors):
    """
    Render a sprite grid to an RGBA image with hard pixel edges
    """

    h, w = len(grid), len(grid[0])
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()

    for r in range(h):
        for c in range(w):
            if grid[r][c] is not None:
                px[c, r] = colors[grid[r][c]] + (255,)

    return img.resize((w * scale, h * scale), Image.NEAREST)


def _outlined(grid, color):
    """
    Add a one-pixel outline around every filled pixel (4-neighborhood)
    """

    h, w = len(grid) + 2, len(grid[0]) + 2
    src = [[None] * w] + [[None] + row + [None] for row in grid] + [[None] * w]
    out = [row[:] for row in src]

    for r in range(h):
        for c in range(w):
            if src[r][c] is None:
                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    rr, cc = r + dr, c + dc

                    if 0 <= rr < h and 0 <= cc < w and src[rr][cc] not in (None, color):
                        out[r][c] = color
                        break

    return out


def _halo(w=33, h=11, band=3.2):
    """
    A gold ring seen at an angle, outlined in brown, with a white glint
    """

    grid = [[None] * w for _ in range(h)]
    cx, cy = (w - 1) / 2, (h - 1) / 2
    ax, ay = w / 2, h / 2
    bx, by = ax - band, ay - band * 0.55

    for r in range(h):
        for c in range(w):
            dx, dy = (c - cx) / ax, (r - cy) / ay
            ix, iy = (c - cx) / bx, (r - cy) / by

            if dx * dx + dy * dy <= 1.0 and ix * ix + iy * iy >= 1.0:
                grid[r][c] = "YELLOW"

    # Glint along the top left of the ring
    for c in range(int(w * 0.22), int(w * 0.42)):
        for r in range(h):
            if grid[r][c]:
                grid[r][c] = "WHITE"
                break

    return _outlined(grid, "BROWN")


@lru_cache(maxsize=None)
def _logo_sword(path, color_items):
    """
    Return the sword as a sprite grid and the (x, y) in the logo of its top-left corner
    """

    lut = {rgb: name for name, rgb in color_items}
    arr = np.array(Image.open(path).convert("RGB"))
    h, w, _ = arr.shape
    grid = [
        [lut.get(tuple(int(v) for v in arr[y, x])) for x in range(w)] for y in range(h)
    ]

    # Blade axis from its white and light gray pixels, leaving out the birds
    pts = [
        (x, y)
        for y in range(h)
        for x in range(w)
        if grid[y][x] in ("WHITE", "LTGRAY") and not (y < 108 and x < 170)
    ]
    p = np.array(pts, dtype=float)
    center = p.mean(axis=0)
    d = np.linalg.svd(p - center)[2][0]

    if d[1] < 0:
        d = -d  # Point toward the hilt (down and left)

    n = np.array([-d[1], d[0]])
    out = [[None] * w for _ in range(h)]

    for y in range(h):
        for x in range(w):
            v = np.array([x, y], dtype=float) - center
            t, o = float(v @ d), float(v @ n)
            col = grid[y][x]
            in_guard = GUARD_T[0] <= t <= GUARD_T[1] and abs(o) <= GUARD_HALF_WIDTH

            if in_guard and col in ("YELLOW", "BROWN", "WHITE", "LTGRAY"):
                out[y][x] = col
            elif abs(o) <= SWORD_BAND:
                if col in ("WHITE", "LTGRAY"):
                    out[y][x] = col
                elif col != "LTCYAN" and not in_guard:
                    out[y][x] = _hidden_blade(
                        grid, x, y, w, h
                    )  # Hidden behind the beam or text

    rows = [i for i, r in enumerate(out) if any(r)]
    cols = [j for j in range(w) if any(r[j] for r in out)]

    return [r[cols[0] : cols[-1] + 1] for r in out[rows[0] : rows[-1] + 1]], (
        cols[0],
        rows[0],
    )


def _hidden_blade(grid, x, y, w, h):
    """
    Blade pixel for a hidden spot, the nearest visible one along the blade
    """

    for k in range(1, 60):
        for sign in (1, -1):
            xx, yy = x + sign * k * SWORD_STEP[0], y + sign * k * SWORD_STEP[1]

            if 0 <= xx < w and 0 <= yy < h:
                col = grid[yy][xx]

                if col in ("WHITE", "LTGRAY"):
                    return col

                if col == "LTCYAN":
                    return None

    return None
